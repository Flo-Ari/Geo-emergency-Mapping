"""Full source geometry analysis; never count a clipped/simplified browser viewport."""
import json
from pathlib import Path
from sqlalchemy import select,func
from shapely.geometry import shape,mapping,Point
from app.models.spatial import Dataset,POI,LayerFeature,WorkspaceData
from app.services import layer_index
from app.services.disaster import geodesic_area,population_in_geometry
from app.services.raster_assets import asset_path


def source(db,id):
    if id>0:
        row=db.get(Dataset,id)
        if not row:raise ValueError('POI 图层不存在')
        return row.name,POI.geom,POI.dataset_id==id
    if id==-4:key=layer_index.ensure_administrative(db);name='2026中国行政区划'
    elif id in {-2,-3}:
        raw=json.loads((Path(__file__).parents[1]/'data'/'demo-models.geojson').read_text())
        features=[f for f in raw['features'] if f['properties']['layer_id']==id]
        key=f'default:{id}';name='武汉市模拟建筑模型' if id==-2 else '武汉市模拟三维模型'
        layer_index.ensure_index(db,key,'seed-v1',lambda:features)
    elif id<-10000:
        row=db.get(WorkspaceData,-id-10000)
        if not row:raise ValueError('数据图层不存在')
        name=row.name
        if row.meta.get('kind')=='asset-model':
            key=f'model:{row.id}';lon=row.meta.get('longitude');lat=row.meta.get('latitude')
            if lon is None or lat is None:raise ValueError('模型缺少位置')
            layer_index.ensure_index(db,key,row.checksum,lambda:[{'geometry':mapping(Point(lon,lat)),'properties':{}}])
        elif row.meta.get('has_geometry'):key=layer_index.ensure_workspace(db,row)
        else:raise ValueError('该图层没有可统计的矢量要素')
    else:raise ValueError('该图层没有可统计的矢量要素')
    return name,LayerFeature.geom,LayerFeature.source==key


def range_geometry(db,id):
    name,geom,where=source(db,id)
    raw=db.scalar(select(func.ST_AsGeoJSON(func.ST_UnaryUnion(func.ST_Collect(geom)))).where(where,func.ST_GeometryType(geom).in_(['ST_Polygon','ST_MultiPolygon'])))
    if not raw:raise ValueError('选择的范围图层没有面要素')
    region=shape(json.loads(raw))
    if region.is_empty or not region.is_valid:raise ValueError('选择的面范围为空或无效')
    return name,region


def analyse(db,range_id,targets,population_id=None):
    name,region=range_geometry(db,range_id)
    area=geodesic_area(region);sql_region=func.ST_SetSRID(func.ST_GeomFromGeoJSON(json.dumps(mapping(region))),4326)
    items=[]
    for id in dict.fromkeys(targets):
        if id==range_id:continue
        label,geom,where=source(db,id)
        intersects=(where,geom.op('&&')(sql_region),func.ST_Intersects(geom,sql_region))
        count=db.scalar(select(func.count()).where(*intersects)) or 0
        covered=db.scalar(select(func.count()).where(*intersects,func.ST_Covers(sql_region,geom))) or 0
        raw=db.scalar(select(func.ST_AsGeoJSON(func.ST_UnaryUnion(func.ST_Collect(func.ST_Intersection(geom,sql_region))))).where(*intersects,func.ST_GeometryType(geom).in_(['ST_Polygon','ST_MultiPolygon'])))
        items.append({'layer_id':id,'name':label,'feature_count':count,'fully_within':covered,'area_m2':round(geodesic_area(shape(json.loads(raw))),2) if raw else 0})
    population={'population':None,'population_coverage':None,'population_method':''};warning=''
    try:
        path=None
        if population_id is not None:
            if population_id>=-10000:raise ValueError('请选择人口栅格图层')
            row=db.get(WorkspaceData,-population_id-10000)
            if not row or row.meta.get('raster_role')!='population':raise ValueError('所选图层不是人数型人口栅格')
            path=asset_path(row)
        population=population_in_geometry(region,path)
    except (ValueError,OSError) as exc:warning=str(exc)
    return {'range_layer_id':range_id,'range_name':name,'area_m2':round(area,2),'layers':items,'count_method':'原始数据全范围空间相交，包含边界；完全包含数另列；面要素面积为裁剪后去重面积。',**population,'warning':warning}
