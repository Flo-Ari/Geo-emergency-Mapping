"""Full source geometry analysis; never count a clipped/simplified browser viewport."""
import json
from app.storage import REFERENCE_DATA
from pathlib import Path
from sqlalchemy import select,func,literal,union_all,and_
from shapely.geometry import shape,mapping,Point
from sqlalchemy.dialects.postgresql import aggregate_order_by
from app.models.spatial import Dataset,POI,LayerFeature,WorkspaceData
from app.services import layer_index
from app.services.disaster import population_in_geometry
from app.gis.operations import polygon_area
from app.services.raster_assets import asset_path


def source(db,id):
    if id>0:
        row=db.get(Dataset,id)
        if not row:raise ValueError('POI 图层不存在')
        return row.name,POI.geom,POI.dataset_id==id
    if id==-4:key=layer_index.ensure_administrative(db);name='2026中国行政区划'
    elif id in {-2,-3}:
        raw=json.loads((REFERENCE_DATA/'demo-models.geojson').read_text())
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


def analyse(db,range_id,targets,population_id=None):
    name,geom,where=source(db,range_id)
    region=select(func.ST_UnaryUnion(func.ST_Collect(geom)).label('geom')).where(where,func.ST_GeometryType(geom).in_(['ST_Polygon','ST_MultiPolygon'])).cte('analysis_region').prefix_with('MATERIALIZED')
    sql_region=region.c.geom
    summaries=[]
    for id in dict.fromkeys(targets):
        if id==range_id:continue
        label,target_geom,predicate=source(db,id)
        intersects=(predicate,target_geom.op('&&')(sql_region),func.ST_Intersects(target_geom,sql_region))
        # One indexed scan per target: counts and clipped, deduplicated polygon area.
        polygons=func.ST_Collect(func.ST_Intersection(target_geom,sql_region)).filter(func.ST_GeometryType(target_geom).in_(['ST_Polygon','ST_MultiPolygon']))
        summaries.append(select(literal(len(summaries)).label('ordinal'),literal(id).label('layer_id'),literal(label).label('name'),func.count().label('feature_count'),func.count().filter(func.ST_Covers(sql_region,target_geom)).label('fully_within'),polygon_area(func.ST_UnaryUnion(polygons)).label('area_m2')).select_from(target_geom.property.columns[0].table.join(region,and_(*intersects[1:]))).where(predicate).correlate(None))
    population={'population':None,'population_coverage':None,'population_method':''};warning='';path=None
    population_ready=True
    try:
        if population_id is not None:
            if population_id>=-10000:raise ValueError('请选择人口栅格图层')
            row=db.get(WorkspaceData,-population_id-10000)
            if not row or row.meta.get('raster_role')!='population':raise ValueError('所选图层不是人数型人口栅格')
            path=asset_path(row)
    except (ValueError,OSError) as exc:warning=str(exc);population_ready=False
    # The materialized region is shared by every target in this one SQL statement.
    stats=literal('[]')
    if summaries:
        summary=(union_all(*summaries) if len(summaries)>1 else summaries[0]).cte('layer_summaries')
        stats=select(func.jsonb_agg(aggregate_order_by(func.jsonb_build_object('layer_id',summary.c.layer_id,'name',summary.c.name,'feature_count',summary.c.feature_count,'fully_within',summary.c.fully_within,'area_m2',summary.c.area_m2),summary.c.ordinal))).scalar_subquery()
    result=db.execute(select(func.ST_IsEmpty(sql_region),func.ST_IsValid(sql_region),polygon_area(sql_region),func.ST_AsGeoJSON(sql_region,17) if population_ready else literal(None),stats)).one()
    empty,valid,area,raw,items=result
    if empty is None or empty or not valid:raise ValueError('选择的范围图层没有有效面要素')
    if isinstance(items,str):items=json.loads(items)
    for item in items:item['area_m2']=round(item['area_m2'],2)
    # Rasterio/GDAL reads bounded disk windows. Only this final mask leaves PostGIS.
    if population_ready:
        try:population=population_in_geometry(shape(json.loads(raw)),path)
        except (ValueError,OSError) as exc:warning=str(exc)
    return {'range_layer_id':range_id,'range_name':name,'area_m2':round(float(area),2),'layers':items,'count_method':'PostGIS 原始数据全范围空间相交，包含边界；完全包含数另列；面要素经数据库裁剪、去重融合后计算 WGS84 椭球面积。',**population,'warning':warning}
