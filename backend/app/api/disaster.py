from typing import Literal
from fastapi import APIRouter,HTTPException,Query
from pydantic import Field
from app.api.routes import DB
from app.api.workspace import get_layer,insert_collection,describe
from app.schemas.spatial import StrictModel
from app.schemas.bounds import BBox,parse_bbox
from app.services.disaster import analyse,GEOD
router=APIRouter(prefix='/api/tools',tags=['测量与受灾区域分析'])

class Disaster(StrictModel):
    image_id:int=Field(gt=0)
    reference_id:int|None=Field(default=None,gt=0)
    hazard:Literal['flood','fire','earthquake']
    bbox:BBox
    green:int=Field(default=1,ge=1,le=100)
    nir:int=Field(default=3,ge=1,le=100)
    swir:int=Field(default=4,ge=1,le=100)
    threshold:float=Field(default=.2,ge=-2,le=10)

@router.post('/disaster')
def disaster(body:Disaster,db:DB):
    row=get_layer(db,body.image_id);reference=get_layer(db,body.reference_id) if body.reference_id else None
    if row.meta.get('raster_role')=='population':raise HTTPException(422,'人口数据不能作为遥感灾情影像')
    if body.reference_id==body.image_id:raise HTTPException(422,'灾前与灾后影像不能相同')
    bounds=parse_bbox(body.bbox)
    if bounds[0]>=bounds[2]:raise HTTPException(422,'分析范围暂不支持跨日期变更线')
    try:result=analyse(row,reference,bounds,body.hazard,body.green,body.nir,body.swir,body.threshold)
    except (ValueError,OSError) as exc:raise HTTPException(422,str(exc)) from exc
    if result['pixel_count']:
        import uuid
        name={'flood':'水灾','fire':'火灾','earthquake':'地震'}[body.hazard]+'候选受灾区域'
        properties={k:v for k,v in result.items() if k!='geometry'}
        layer,_=insert_collection(db,{'type':'FeatureCollection','features':[{'type':'Feature','geometry':result['geometry'],'properties':{'name':name,**properties}}]},name,'受灾区域分析 · '+row.name,uuid.uuid4().hex)
        layer.meta={**layer.meta,'group':'user','analysis':properties};result['layer']=describe(layer)
    else:result['layer']=None
    return {k:v for k,v in result.items() if k!='geometry'}

class Measurement(StrictModel):
    kind:Literal['distance','area']
    coordinates:list[list[float]]=Field(min_length=2,max_length=1000)

@router.post('/measure')
def measure(body:Measurement):
    coords=body.coordinates
    if any(len(p)!=2 or not all(__import__('math').isfinite(v) for v in p) or not(-180<=p[0]<=180 and -90<=p[1]<=90) for p in coords):raise HTTPException(422,'坐标须为有效 WGS84 经度、纬度')
    if body.kind=='distance':
        if len(coords)!=2:raise HTTPException(422,'距离测量需要恰好两个点')
        return {'meters':abs(GEOD.inv(*coords[0],*coords[1])[2]),'method':'WGS84 椭球大地线'}
    if len(coords)<3:raise HTTPException(422,'面积测量至少需要三个顶点')
    from shapely.geometry import Polygon
    from app.services.disaster import geodesic_area
    polygon=Polygon(coords)
    if not polygon.is_valid or polygon.is_empty:raise HTTPException(422,'测量范围不能自交或为空')
    return {'square_meters':geodesic_area(polygon),'method':'WGS84 椭球面积'}
