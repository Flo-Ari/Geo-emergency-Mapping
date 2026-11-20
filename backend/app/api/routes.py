import secrets
import json
from shapely.geometry import shape
from typing import Annotated
from fastapi import APIRouter, Depends, File, Form, Header, HTTPException, Query, UploadFile
from sqlalchemy import select, text, func
from sqlalchemy.orm import Session
from app.core.config import get_settings
from app.core.database import get_session
from app.models.spatial import Dataset, POI
from app.schemas.spatial import Filters, WithinRequest, FeatureCollection, Layer, Health, ImportResult
from app.gis.queries import query_pois
from app.services.importer import import_pois, MAX_UPLOAD_BYTES

router = APIRouter(prefix='/api')
DB = Annotated[Session, Depends(get_session)]


def require_admin(authorization: Annotated[str | None, Header()] = None):
    expected = 'Bearer ' + get_settings().admin_api_token.get_secret_value()
    if not authorization or not secrets.compare_digest(authorization.encode(), expected.encode()):
        raise HTTPException(401, '需要有效的管理员 Bearer 令牌', headers={'WWW-Authenticate': 'Bearer'})


@router.get('/health', response_model=Health)
def health(session: DB):
    version = session.scalar(text('SELECT PostGIS_Lib_Version()'))
    return Health(status='ok', database='connected', postgis=version)


@router.get('/layers', response_model=list[Layer])
def layers(session: DB):
    rows = session.scalars(select(Dataset).order_by(Dataset.id)).all()
    return [Layer.model_validate(row).model_copy(update={'group':'default' if row.checksum == 'a61d0d3e91bbca779760da898e470b8cac4cefdcd8a4b92b1a1799244eb5e89f' else 'user'}) for row in rows]


@router.get('/layers/{id}/bounds')
def layer_bounds(id:int,session:DB):
    raw=session.scalar(select(func.ST_AsGeoJSON(func.ST_Envelope(func.ST_Extent(POI.geom)))).where(POI.dataset_id==id))
    return {'bounds':list(shape(json.loads(raw)).bounds) if raw else None}


@router.get('/pois', response_model=FeatureCollection)
def pois(session: DB, filters: Annotated[Filters, Query()]):
    return query_pois(session, filters)


@router.post('/analysis/within', response_model=FeatureCollection)
def within(request: WithinRequest, session: DB):
    return query_pois(session, request, request.geometry)


@router.post('/admin/imports', response_model=ImportResult, dependencies=[Depends(require_admin)])
def import_data(session: DB, file: Annotated[UploadFile, File()],
                name: Annotated[str, Form(min_length=1, max_length=120)],
                source: Annotated[str, Form(min_length=1, max_length=500)],
                srid: Annotated[int, Form(ge=4326, le=4326)] = 4326):
    if not name.strip() or not source.strip():
        raise HTTPException(422, '数据名称和来源不能为空')
    content = file.file.read(MAX_UPLOAD_BYTES + 1)
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, '文件不能超过 2 MiB')
    try:
        return import_pois(session, content, file.filename or '', name.strip(), source.strip())
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc

@router.get('/layers/{id}/download')
def download_dataset(id:int,session:DB):
    from fastapi.responses import StreamingResponse
    from app.models.spatial import POI
    if not session.get(Dataset,id):raise HTTPException(404,'图层不存在')
    def parts():
        yield '{"type":"FeatureCollection","features":['
        first=True
        for row in session.execute(select(POI.id,POI.name,POI.category,func.ST_AsGeoJSON(POI.geom)).where(POI.dataset_id==id).execution_options(yield_per=250)):
            if not first:yield ','
            first=False
            yield json.dumps({'type':'Feature','id':row[0],'properties':{'name':row[1],'category':row[2]},'geometry':json.loads(row[3])},ensure_ascii=False)
        yield ']}'
    return StreamingResponse(parts(),media_type='application/geo+json')

@router.get('/administrative/download')
def download_administrative():
    from app.services import administrative as admin
    from shapely.geometry import mapping
    from fastapi.responses import StreamingResponse
    def parts():
        yield '{"type":"FeatureCollection","features":['
        for index,(code,(name,geom)) in enumerate(admin.boundaries().items()):
            if index:yield ','
            yield json.dumps({'type':'Feature','properties':{'name':name,'code':code},'geometry':mapping(geom)},ensure_ascii=False)
        yield ']}'
    return StreamingResponse(parts(),media_type='application/geo+json')
