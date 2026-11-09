import hashlib
import json
import math
import uuid
from typing import Annotated, Literal
from fastapi import APIRouter, HTTPException, UploadFile, File, Form, Depends, Query
from fastapi.responses import Response
from pydantic import Field
from sqlalchemy import select, text
from shapely.geometry import shape, mapping
from app.api.routes import DB, require_admin
from app.models.spatial import WorkspaceData
from app.schemas.spatial import StrictModel
from app.services import administrative as admin
from app.services.viewport import Viewport
from app.schemas.bounds import BBox, parse_bbox
from app.services import layer_index

router = APIRouter(prefix='/api', tags=['图层与范围'])

class Codes(StrictModel):
    codes: list[str] = Field(min_length=1,max_length=3000)

class Area(StrictModel):
    type: str
    coordinates: list

    def validated(self):
        if self.type not in {'Polygon','MultiPolygon'}: raise ValueError('范围必须为 Polygon 或 MultiPolygon')
        geom = shape(self.model_dump())
        if self.type=='MultiPolygon' and not geom.is_valid:
            from shapely.ops import unary_union
            if any(not g.is_valid for g in geom.geoms):raise ValueError('范围几何无效')
            geom=unary_union(geom.geoms)
        if geom.is_empty or not geom.is_valid: raise ValueError('范围几何无效')
        validate_geometry(mapping(geom))
        return mapping(geom)


def validate_geometry(geometry):
    geom = shape(geometry)
    if geom.is_empty or not geom.is_valid: raise ValueError('空间几何无效')
    west,south,east,north=geom.bounds
    if not all(math.isfinite(n) for n in geom.bounds) or west < -180 or east > 180 or south < -90 or north > 90:
        raise ValueError('请使用 WGS84 经纬度')
    return geom


def normalize_collection(raw,limit=5000):
    if not isinstance(raw,dict) or raw.get('type') != 'FeatureCollection' or not isinstance(raw.get('features'),list) or not 1 <= len(raw['features']) <= limit:
        raise ValueError('需要包含 1–5000 条要素的 GeoJSON FeatureCollection')
    result=[]
    for i,f in enumerate(raw['features']):
        if f.get('type') != 'Feature': raise ValueError('要素格式无效')
        geom=validate_geometry(f['geometry'])
        props=f.get('properties') or {}
        if not isinstance(props,dict): raise ValueError('属性必须为对象')
        result.append({'type':'Feature','id':i,'geometry':mapping(geom),'properties':props})
    return {'type':'FeatureCollection','features':result}


def collection_meta(collection):
    features=collection.get('features',[])
    boxes=[shape(f['geometry']).bounds for f in features]
    bounds=[min(b[0] for b in boxes),min(b[1] for b in boxes),max(b[2] for b in boxes),max(b[3] for b in boxes)] if boxes else None
    return {'format':'GeoJSON','feature_count':len(features),'has_geometry':bool(features),'range':any(f['geometry']['type'] in {'Polygon','MultiPolygon'} for f in features),'bounds':bounds}


def describe(row):
    return {'id':row.id,'name':row.name,'source':row.source,'imported_at':row.imported_at,'format':'GeoJSON','feature_count':0,'has_geometry':False,'range':False,'bounds':None,**row.meta}


def insert_collection(db,raw,name,source,checksum=None):
    collection=normalize_collection(raw)
    checksum=checksum or hashlib.sha256(json.dumps(collection,sort_keys=True).encode()).hexdigest()
    existing=db.scalar(select(WorkspaceData).where(WorkspaceData.checksum==checksum))
    if existing:return existing,True
    row=WorkspaceData(name=name,source=source,checksum=checksum,payload=collection,meta=collection_meta(collection))
    db.add(row);db.flush()
    return row,False

@router.get('/administrative/tree')
def admin_tree():
    return admin.tree()

@router.get('/administrative/features')
def admin_features(db:DB,view:Annotated[Viewport,Query()]):
    return layer_index.viewport_features(db,layer_index.ensure_administrative(db),view)

@router.post('/administrative/resolve')
def admin_resolve(body:Codes):
    try:return {'type':'FeatureCollection','features':[{'type':'Feature','properties':{},'geometry':admin.resolve_codes(tuple(sorted(set(body.codes))))}]}
    except ValueError as exc:raise HTTPException(422,str(exc)) from exc

@router.get('/workspace/layers')
def layers(db:DB):
    from app.services.raster_assets import ensure_population
    ensure_population(db)
    return [describe(row) for row in db.scalars(select(WorkspaceData).order_by(WorkspaceData.id))]

@router.post('/workspace/ranges',status_code=201)
def create_range(body:Area,db:DB,used_names:Annotated[list[str]|None,Query()]=None,shape_type:Literal['rectangle','circle','polygon']|None=None):
    try:geometry=body.validated()
    except (ValueError,TypeError,KeyError) as exc:raise HTTPException(422,str(exc)) from exc
    # Use current workspace names so removed ranges release their automatic ordinal.
    db.execute(text('SELECT pg_advisory_xact_lock(7642081)'))
    names=set(used_names) if used_names is not None else set(db.scalars(select(WorkspaceData.name)))
    prefix={'rectangle':'矩形范围','circle':'圆形范围','polygon':'自定义范围'}.get(shape_type,'范围')
    n=1
    while f'{prefix}{n}' in names:n+=1
    row,_=insert_collection(db,{'type':'FeatureCollection','features':[{'type':'Feature','geometry':geometry,'properties':{'name':f'{prefix}{n}'}}]},f'{prefix}{n}','地图绘制范围',uuid.uuid4().hex)
    return describe(row)

@router.post('/workspace/imports',dependencies=[Depends(require_admin)])
def upload(db:DB,file:Annotated[UploadFile,File()],name:Annotated[str,Form(min_length=1,max_length=120)],source:Annotated[str,Form(min_length=1,max_length=500)]):
    content=file.file.read(2*1024*1024+1)
    if len(content)>2*1024*1024:raise HTTPException(413,'文件不能超过 2 MiB')
    try:
        if not name.strip() or not source.strip():raise ValueError('名称和来源不能为空')
        raw=json.loads(content.decode('utf-8-sig'),parse_constant=lambda _: (_ for _ in ()).throw(ValueError('不能包含 NaN/Infinity')))
        row,duplicate=insert_collection(db,raw,name.strip(),source.strip(),hashlib.sha256(content).hexdigest())
        return {'dataset':describe(row),'duplicate':duplicate}
    except (ValueError,TypeError,KeyError) as exc:raise HTTPException(422,'GeoJSON 格式无效：'+str(exc)) from exc


def get_layer(db,id):
    row=db.get(WorkspaceData,id)
    if not row:raise HTTPException(404,'图层不存在')
    return row

@router.get('/workspace/layers/{id}/features')
def layer_features(id:int,db:DB,view:Annotated[Viewport,Query()]):
    row=get_layer(db,id)
    return layer_index.viewport_features(db,layer_index.ensure_workspace(db,row),view)


@router.get('/workspace/layers/{id}/bounds')
def layer_bounds(id:int,db:DB):
    row=get_layer(db,id)
    return {'bounds':row.meta.get('bounds') or layer_index.bounds(db,layer_index.ensure_workspace(db,row))}


@router.get('/administrative/bounds')
def admin_bounds(db:DB):
    return {'bounds':layer_index.bounds(db,layer_index.ensure_administrative(db))}

@router.get('/workspace/layers/{id}/download')
def layer_download(id:int,db:DB):
    row=get_layer(db,id)
    if row.payload.get('asset'):
        from app.services.raster_assets import asset_path
        from fastapi.responses import FileResponse
        try:
            path=asset_path(row)
            return FileResponse(path,filename=row.name+path.suffix)
        except ValueError as exc:raise HTTPException(404,str(exc)) from exc
    if row.payload.get('job'):
        from app.api.fetch import download
        return download(row.payload['job'],row.payload['file'])
    from urllib.parse import quote
    return Response(json.dumps(row.payload,ensure_ascii=False),media_type='application/geo+json',headers={'Content-Disposition':"attachment; filename*=UTF-8''"+quote(row.name+'.geojson')})

@router.post('/workspace/fetch/{key}')
def register_fetch(key:str,db:DB):
    from app.api.fetch import get_job
    from pathlib import Path
    job=get_job(key)
    if job['status'] not in {'completed','failed','cancelled','interrupted'}:raise HTTPException(409,'采集任务尚未完成')
    root=Path(job['output']).resolve()
    for name in job.get('files',[]):
        path=(root/name).resolve()
        if not path.is_relative_to(root) or not path.is_file():continue
        checksum=hashlib.sha256((key+':'+name).encode()).hexdigest()
        if db.scalar(select(WorkspaceData.id).where(WorkspaceData.checksum==checksum)):continue
        payload={'job':key,'file':name,'format':path.suffix.lstrip('.').upper()}
        if path.suffix.lower() in {'.geojson','.json'}:
            try:
                collection=normalize_collection(json.loads(path.read_text(encoding='utf-8')),100000)
                payload.update({**collection_meta(collection),'format':payload['format']})
            except (ValueError,TypeError,KeyError):pass
        elif path.suffix.lower() in {'.tif','.tiff'}:
            from app.services.raster_assets import raster_meta
            payload.update(raster_meta(path))
            if job.get('datasets')==['population'] or path.stem.lower().startswith(('population','pop_')):payload['raster_role']='population'
            elif job.get('datasets')==['dem']:payload['raster_role']='elevation'
            elif job.get('datasets')==['landcover']:payload['raster_role']='landcover'
        db.add(WorkspaceData(name=path.stem[:120],source='数据获取 · '+key,checksum=checksum,payload=payload,meta={key:payload[key] for key in ('format','has_geometry','feature_count','range','bounds','bands','band_names','raster_role') if key in payload}))
    db.flush()
    return {'registered':True}


@router.get('/workspace/layers/{id}/preview')
def raster_preview(id:int,db:DB,bbox:Annotated[BBox,Query()]):
    """Bounded-size WGS84 preview; the original raster remains the downloadable result."""
    from app.services.raster_assets import asset_path
    row=get_layer(db,id)
    try:path=asset_path(row)
    except ValueError as exc:raise HTTPException(404,str(exc)) from exc
    if not row.meta.get('bounds'):raise HTTPException(404,'此图层没有栅格预览')
    return Response(make_raster_preview(str(path),path.stat().st_mtime_ns,tuple(parse_bbox(bbox))),media_type='image/png',headers={'Cache-Control':'private, max-age=3600'})


from functools import lru_cache
@lru_cache(maxsize=16)
def make_raster_preview(path,modified,bounds):
    import numpy as np
    import rasterio
    from rasterio.vrt import WarpedVRT
    from rasterio.enums import Resampling
    from rasterio.io import MemoryFile
    from rasterio.transform import from_bounds
    west,south,east,north=bounds
    # Clients split dateline windows before requesting a raster.
    if west>=east:raise HTTPException(422,'栅格窗口不能跨越日期变更线')
    width=max(1,round(768*min(1,(east-west)/(north-south))))
    height=max(1,round(768*min(1,(north-south)/(east-west))))
    with rasterio.open(path) as src, WarpedVRT(src,crs='EPSG:4326',transform=from_bounds(west,south,east,north,width,height),width=width,height=height,resampling=Resampling.nearest,add_alpha=True) as vrt:
        band=vrt.read(1,out_shape=(height,width),masked=True)
        valid=(vrt.dataset_mask(out_shape=(height,width))>0)&~np.ma.getmaskarray(band)&np.isfinite(band.data)
        gray=np.zeros((height,width),dtype='uint8')
        if valid.any():
            low,high=np.percentile(band.data[valid],[2,98]);high=max(high,low+1)
            gray[valid]=(np.clip((band.data[valid]-low)/(high-low),0,1)*255).astype('uint8')
        if 'landscan-mosaic' in path:
            positive=valid&(band.data>0)
            intensity=np.zeros((height,width),dtype='float32')
            if positive.any():
                log=np.log1p(band.data[positive]);lo,hi=np.percentile(log,[2,98]);intensity[positive]=np.clip((log-lo)/max(float(hi-lo),.01),0,1)
            colors=[np.interp(intensity,[0,.35,.7,1],ramp).astype('uint8') for ramp in ([72,72,244,205],[190,204,177,68],[254,190,76,58])]
            alpha=np.where(positive,40+intensity*130,0).astype('uint8');image=np.stack([*colors,alpha])
        else:image=np.stack([gray,gray,gray,valid.astype('uint8')*255])
        with MemoryFile() as output:
            with output.open(driver='PNG',width=width,height=height,count=4,dtype='uint8') as dest:dest.write(image)
            return output.read()
