"""Authenticated third-party ingestion, distinct from the operator's own layer uploads."""
import hashlib,json,uuid
from datetime import datetime,timezone
from typing import Annotated,Literal
from fastapi import APIRouter,Depends,HTTPException,Query,UploadFile,File,Form
from fastapi.responses import FileResponse
from pydantic import Field,HttpUrl,field_validator
from sqlalchemy import select,cast,Float,and_,or_
from app.api.routes import DB,require_admin
from app.api.workspace import insert_collection
from app.schemas.spatial import StrictModel
from app.schemas.bounds import BBox,parse_bbox
from app.models.spatial import ExternalResource,WorkspaceData
from app.services.external import describe_resource,ensure_demo,record_live
from app.services.raster_assets import ASSETS,raster_meta
from app.services.locations import is_report,is_news_query,classify
router=APIRouter(prefix='/api/external',tags=['第三方资源与实况'])

class Resource(StrictModel):
    name:str=Field(min_length=1,max_length=200)
    importer:str=Field(min_length=1,max_length=120)
    resource_type:Literal['satellite','model','line','polygon','point','text']
    discovered_at:datetime=Field(default_factory=lambda:datetime.now(timezone.utc))
    collection:dict|None=None
    content:str=Field(default='',max_length=6000)
    category:Literal['damage','rescue','command']|None=None
    longitude:float|None=Field(default=None,ge=-180,le=180)
    latitude:float|None=Field(default=None,ge=-90,le=90)
    location_name:str=Field(default='',max_length=200)
    source_url:HttpUrl|None=None
    @field_validator('discovered_at')
    @classmethod
    def zoned(cls,value):
        if value.tzinfo is None:raise ValueError('发现时间须包含时区')
        return value

class Live(StrictModel):
    content:str=Field(min_length=1,max_length=2000)
    bbox:BBox
    category:Literal['damage','rescue','command']|None=None
    longitude:float|None=Field(default=None,ge=-180,le=180)
    latitude:float|None=Field(default=None,ge=-90,le=90)
    @field_validator('content')
    @classmethod
    def nonempty(cls,value):
        if not value.strip():raise ValueError('内容不能为空')
        return value.strip()

def ingest(db,body,asset=None):
    if not body.name.strip() or not body.importer.strip():raise HTTPException(422,'资源名称和导入方不能为空')
    if (body.longitude is None)!=(body.latitude is None):raise HTTPException(422,'经纬度须同时提供')
    layer=None
    if body.resource_type in {'point','line','polygon'}:
        if not body.collection:raise HTTPException(422,'请提供 WGS84 GeoJSON collection')
        allowed={'point':{'Point','MultiPoint'},'line':{'LineString','MultiLineString'},'polygon':{'Polygon','MultiPolygon'}}[body.resource_type]
        if any(f.get('geometry',{}).get('type') not in allowed for f in body.collection.get('features',[])):raise HTTPException(422,'几何类型与资源类型不一致')
        try:layer,_=insert_collection(db,body.collection,body.name[:120],body.importer,uuid.uuid4().hex)
        except (ValueError,TypeError,KeyError) as exc:raise HTTPException(422,'资源几何无效：'+str(exc)) from exc
        layer.meta={**layer.meta,'group':'third_party'}
    elif body.resource_type in {'satellite','model'}:
        if not asset:raise HTTPException(422,'影像/模型请使用带文件的 /upload 接口')
        if body.resource_type=='satellite':
            try:meta={**raster_meta(asset),'raster_role':'remote_sensing'}
            except Exception as exc:raise HTTPException(422,'无法读取带坐标系的 GeoTIFF') from exc
        else:
            if body.longitude is None:raise HTTPException(422,'三维模型须提供 longitude / latitude 锚点')
            meta={'format':'GLB' if asset.suffix=='.glb' else 'glTF','kind':'asset-model','model_url':f'/api/external/assets/{asset.name}','longitude':body.longitude,'latitude':body.latitude,'height':0,'bounds':[body.longitude,body.latitude,body.longitude,body.latitude]}
        layer=WorkspaceData(name=body.name[:120],source=body.importer,checksum=uuid.uuid4().hex,payload={'asset':'external:'+asset.name},meta={**meta,'group':'third_party'});db.add(layer);db.flush()
    elif not body.content.strip():raise HTTPException(422,'文字资源需要 content')
    if body.longitude is not None:location={'name':body.location_name,'longitude':body.longitude,'latitude':body.latitude,'precision':'第三方提供坐标'}
    elif layer and layer.meta.get('bounds'):
        b=layer.meta['bounds'];location={'name':body.location_name or body.name,'longitude':(b[0]+b[2])/2,'latitude':(b[1]+b[3])/2,'precision':'资源范围代表点'}
    else:
        from app.services.locations import locate_text
        try:location=locate_text(body.name+' '+body.content,[70,15,140,55],allow_view_fallback=False)
        except ValueError as exc:raise HTTPException(422,str(exc)) from exc
    row=ExternalResource(key=uuid.uuid4().hex,name=body.name,importer=body.importer,resource_type=body.resource_type,origin='external',content=body.content,category=body.category or classify(body.content),location=location,meta={'submission_type':'news' if body.source_url else 'live',**({'url':str(body.source_url)} if body.source_url else {})},layer_id=layer.id if layer else None,discovered_at=body.discovered_at)
    db.add(row);db.flush();return describe_resource(row)

@router.post('/resources',dependencies=[Depends(require_admin)],status_code=201)
def create_resource(body:Resource,db:DB):return ingest(db,body)

@router.post('/upload',dependencies=[Depends(require_admin)],status_code=201)
def upload_resource(db:DB,metadata:Annotated[str,Form(max_length=40000)],file:Annotated[UploadFile,File()]):
    try:body=Resource.model_validate_json(metadata)
    except ValueError as exc:raise HTTPException(422,'metadata 格式无效') from exc
    from pathlib import Path
    suffix=Path(file.filename or '').suffix.lower()
    if body.resource_type=='satellite' and suffix not in {'.tif','.tiff'} or body.resource_type=='model' and suffix not in {'.glb','.gltf'}:raise HTTPException(422,'影像仅支持 GeoTIFF，模型仅支持自包含 GLB/glTF')
    if body.resource_type not in {'satellite','model'}:raise HTTPException(422,'矢量与文字请使用 JSON 接口')
    ASSETS.mkdir(parents=True,exist_ok=True);path=ASSETS/(uuid.uuid4().hex+suffix)
    try:
        size=0
        with path.open('xb') as out:
            while chunk:=file.file.read(1024*1024):
                size+=len(chunk)
                if size>256*1024*1024:raise HTTPException(413,'单份资源不能超过 256 MiB')
                out.write(chunk)
        if suffix=='.glb':
            with path.open('rb') as src:
                if src.read(4)!=b'glTF':raise HTTPException(422,'GLB 文件头无效')
        if suffix=='.gltf':
            model=json.loads(path.read_text());uris=[v.get('uri','') for group in ('buffers','images') for v in model.get(group,[])]
            if any(uri and not uri.startswith('data:') for uri in uris):raise HTTPException(422,'glTF 必须自包含；外部文件请打包为 GLB')
        return ingest(db,body,path)
    except Exception:
        path.unlink(missing_ok=True);raise

@router.get('/assets/{filename}')
def asset(filename:str):
    from pathlib import Path
    if Path(filename).name!=filename or Path(filename).suffix not in {'.glb','.gltf'}:raise HTTPException(404,'模型不存在')
    path=(ASSETS/filename).resolve()
    if not path.is_relative_to(ASSETS.resolve()) or not path.is_file():raise HTTPException(404,'模型不存在')
    return FileResponse(path,media_type='model/gltf-binary' if path.suffix=='.glb' else 'model/gltf+json')

@router.get('/resources')
def resources(db:DB,before:int|None=None,limit:int=Query(default=20,ge=1,le=50)):
    ensure_demo(db)
    stmt=select(ExternalResource).where(ExternalResource.origin.in_(['external','demo']))
    if before:
        anchor=db.get(ExternalResource,before)
        if anchor:stmt=stmt.where(or_(ExternalResource.imported_at<anchor.imported_at,and_(ExternalResource.imported_at==anchor.imported_at,ExternalResource.id<before)))
    rows=list(db.scalars(stmt.order_by(ExternalResource.imported_at.desc(),ExternalResource.id.desc()).limit(limit+1)))
    return {'items':[describe_resource(r) for r in rows[:limit]],'next':rows[limit-1].id if len(rows)>limit else None}

@router.get('/live')
def live(db:DB,bbox:Annotated[BBox,Query()],before:int|None=None,limit:int=Query(default=20,ge=1,le=50)):
    ensure_demo(db);west,south,east,north=parse_bbox(bbox)
    stmt=select(ExternalResource).where(ExternalResource.resource_type=='text',ExternalResource.origin!='news',cast(ExternalResource.location['latitude'].astext,Float).between(south,north))
    lng=cast(ExternalResource.location['longitude'].astext,Float)
    stmt=stmt.where(lng.between(west,east) if west<=east else (lng>=west)|(lng<=east))
    if before:
        anchor=db.get(ExternalResource,before)
        if anchor:stmt=stmt.where(or_(ExternalResource.discovered_at<anchor.discovered_at,and_(ExternalResource.discovered_at==anchor.discovered_at,ExternalResource.id<before)))
    rows=list(db.scalars(stmt.order_by(ExternalResource.discovered_at.desc(),ExternalResource.id.desc()).limit(limit+1)))
    return {'items':[describe_resource(r) for r in rows[:limit]],'next':rows[limit-1].id if len(rows)>limit else None}

@router.post('/live',status_code=201)
def add_live(body:Live,db:DB):
    if (body.longitude is None)!=(body.latitude is None):raise HTTPException(422,'经纬度须同时提供')
    location={'name':'手动指定位置','longitude':body.longitude,'latitude':body.latitude,'precision':'用户指定坐标'} if body.longitude is not None else None
    return describe_resource(record_live(db,body.content,parse_bbox(body.bbox),body.category,location=location))

@router.post('/interpret')
def interpret(body:Live,db:DB):
    if is_news_query(body.content):return {'record':None,'intent':'news'}
    if not is_report(body.content):return {'record':None,'intent':'other'}
    return {'record':describe_resource(record_live(db,body.content,parse_bbox(body.bbox),body.category,origin='agent'))}

@router.get('/news')
def news(db:DB,bbox:Annotated[BBox,Query()],cursor:str|None=Query(default=None,max_length=100)):
    from app.services.news import page
    try:return page(db,parse_bbox(bbox),cursor)
    except ValueError as exc:raise HTTPException(422,str(exc)) from exc
