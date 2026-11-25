"""Integrated geofetch jobs. The map polygon is the single source of clipping geometry."""
import json
import hashlib
import re
import uuid
from pathlib import Path
from typing import Literal
from fastapi import APIRouter, HTTPException, BackgroundTasks
from fastapi.responses import FileResponse
from pydantic import Field
from app.schemas.spatial import StrictModel
from app.api.workspace import Area, get_layer
from app.api.routes import DB
from app.services.layer_index import area as layer_area
from app.services.layer_index import administrative_area
from app.integrations import get_tool
engine = get_tool('geofetch')
CATALOG, DATA, SOURCES, RUNTIME = engine.catalog, engine.data, engine.sources, engine.runtime
manager = engine.jobs
router = APIRouter(prefix='/api/fetch', tags=['基础地理数据'])
Dataset = Literal['dem', 'population', 'roads', 'medical', 'hydro', 'landcover', 'euluc', 'events']
class FetchRequest(StrictModel):
    datasets: list[Dataset] = Field(min_length=1, max_length=8)
    geometry: Area | None = None
    layer_id: int | None = Field(default=None,gt=0)
    admin_codes: list[str] = Field(default_factory=list, max_length=3000)
    event_limit: int = Field(default=3, ge=1, le=100)
    event_codes: list[str] = Field(default_factory=list, max_length=70)
    euluc_member: str = Field(default='', max_length=300)

def get_job(key):
    with manager.lock:
        if key not in manager.jobs:
            raise HTTPException(404, '采集任务不存在')
        return dict(manager.jobs[key])

@router.get('/catalog')
def catalog():
    return {'datasets': CATALOG, 'local_sources': {'landcover': bool(list((SOURCES/'landcover').glob('*.zip'))), 'euluc': bool(list((SOURCES/'euluc').glob('*.zip')))}}

@router.post('/jobs', status_code=201)
def create(body: FetchRequest,db:DB):
    try:
        if sum((bool(body.geometry),bool(body.admin_codes),body.layer_id is not None))>1:raise ValueError('请选择一种范围来源')
        geometry = layer_area(db,get_layer(db,body.layer_id)) if body.layer_id is not None else administrative_area(db,body.admin_codes) if body.admin_codes else body.geometry.validated() if body.geometry else None
    except (ValueError,TypeError,KeyError) as exc: raise HTTPException(422,str(exc)) from exc
    datasets = list(dict.fromkeys(body.datasets))
    if any(d != 'events' for d in datasets) and geometry is None:
        raise HTTPException(422, '请先在地图选择裁剪范围')
    if 'landcover' in datasets and not list((SOURCES/'landcover').glob('*.zip')):
        raise HTTPException(422, '尚未配置土地覆盖源数据，请将源 ZIP 放入 data/geofetch_download/landcover')
    if 'euluc' in datasets:
        parts = body.euluc_member.replace('\\', '/').split('/')
        if len(parts) < 2 or any(p in {'', '.', '..'} for p in parts) or not parts[0].lower().endswith('.zip') or not parts[-1].lower().endswith('.shp') or not (SOURCES/'euluc'/parts[0]).is_file():
            raise HTTPException(422, '城市用地成员路径无效，或源 ZIP 尚未配置')
    codes = [code.strip().upper() for code in body.event_codes]
    if any(not re.fullmatch(r'EMSR\d+', code) for code in codes):
        raise HTTPException(422, '事件编号格式应为 EMSR927')
    with manager.lock:
        if sum(j['status'] in {'queued','running','cancelling'} for j in manager.jobs.values()) >= 8:
            raise HTTPException(429, '采集队列已满，请等待当前任务结束')
        run_id = uuid.uuid4().hex
        area = RUNTIME/'areas'/f'{run_id}.geojson'
        if geometry:
            area.parent.mkdir(parents=True, exist_ok=True)
            area.write_text(json.dumps(geometry), encoding='utf-8')
        request = dict(datasets=datasets, area=str(area) if geometry else '', output=str(DATA/run_id), landcover_source=str(SOURCES/'landcover'), euluc_source=str(SOURCES/'euluc'), euluc_member=body.euluc_member, event_limit=body.event_limit, event_codes=codes)
        return manager.create(request)

@router.get('/jobs/{key}')
def detail(key: str):
    job = get_job(key)
    return {field: job.get(field) for field in ('id', 'status', 'datasets', 'completed', 'failed', 'progress', 'archive','error')}

@router.post('/jobs/{key}/cancel')
def cancel(key: str):
    get_job(key)
    return manager.cancel(key)

@router.get('/jobs/{key}/files')
def files(key: str):
    job = get_job(key); root = Path(job['output']).resolve()
    return [dict(name=name, bytes=(root/name).stat().st_size) for name in job.get('files', []) if (root/name).resolve().is_relative_to(root) and (root/name).is_file()]

@router.get('/jobs/{key}/download/{name:path}')
def download(key: str, name: str):
    job = get_job(key); root = Path(job['output']).resolve(); path = (root/name).resolve()
    if name not in job.get('files', []) or not path.is_relative_to(root) or not path.is_file():
        raise HTTPException(404, '文件不存在或不属于此任务')
    return FileResponse(path, filename=path.name)


class ArchiveRequest(StrictModel):
    local_saved: Literal[True]


def archive_products(key: str, db):
    """One transaction; fixed-size binary chunks also preserve rasters and model files."""
    from sqlalchemy import select
    from app.models.spatial import FetchArtifact, FetchArtifactChunk
    job = get_job(key)
    root = Path(job['output']).resolve()
    for name in job.get('files', []):
        path = (root/name).resolve()
        if not path.is_relative_to(root) or not path.is_file():
            raise ValueError('成果文件已不存在')
        if db.scalar(select(FetchArtifact.id).where(FetchArtifact.job_id==key, FetchArtifact.name==name)):
            continue
        artifact = FetchArtifact(job_id=key, name=name, bytes=path.stat().st_size, sha256='')
        db.add(artifact); db.flush()
        digest = hashlib.sha256()
        with path.open('rb') as source:
            sequence = 0
            while block := source.read(1024*1024):
                digest.update(block)
                chunk = FetchArtifactChunk(artifact_id=artifact.id, sequence=sequence, content=block)
                db.add(chunk); db.flush(); db.expunge(chunk)
                sequence += 1
        artifact.sha256 = digest.hexdigest()
    db.flush()


def run_archive(key: str):
    from sqlalchemy.orm import Session
    from app.core.database import engine
    try:
        with Session(engine) as db, db.begin():
            archive_products(key, db)
        status = {'status':'completed', 'message':'成果已保存至数据库'}
    except Exception:
        status = {'status':'failed', 'message':'数据库留存失败，可重试；本地成果不受影响'}
    with manager.lock:
        manager.jobs[key]['archive'] = status
        manager.save(manager.jobs[key])


@router.post('/jobs/{key}/archive', status_code=202)
def archive(key: str, body: ArchiveRequest, background: BackgroundTasks):
    with manager.lock:
        job = get_job(key)
        if job['status'] not in {'completed','failed','cancelled','interrupted'} or not job.get('files'):
            raise HTTPException(409, '请等待成果生成并完成本地保存')
        current = job.get('archive', {})
        if current.get('status') in {'running','completed'}:
            return current
        current = {'status':'running', 'message':'本地保存完成，正在后台留存至数据库'}
        manager.jobs[key]['archive'] = current
        manager.save(manager.jobs[key])
        background.add_task(run_archive, key)
        return current
