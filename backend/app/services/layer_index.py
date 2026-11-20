"""Index immutable GeoJSON once on the server; send only a bounded viewport to clients."""
import hashlib
import json
import os
from pathlib import Path
from sqlalchemy import select, delete, insert, func, text
from geoalchemy2.shape import from_shape
from shapely.geometry import shape, mapping
from app.models.spatial import LayerFeature, SpatialIndexState
from app.services.viewport import envelope
from app.schemas.bounds import parse_bbox


def ensure_index(db,key,signature,load):
    if db.scalar(select(SpatialIndexState.signature).where(SpatialIndexState.key==key))==signature:return
    lock=int.from_bytes(hashlib.sha256(key.encode()).digest()[:8],'big',signed=True)
    db.execute(text('SELECT pg_advisory_xact_lock(:key)'),{'key':lock})
    state=db.get(SpatialIndexState,key,populate_existing=True)
    if state and state.signature==signature:return
    db.execute(delete(LayerFeature).where(LayerFeature.source==key))
    batch=[]
    for i,f in enumerate(load()):
        batch.append({'source':key,'feature_id':i,'properties':f.get('properties') or {},'geom':from_shape(shape(f['geometry']),srid=4326)})
        if len(batch)==250:db.execute(insert(LayerFeature),batch);batch=[]
    if batch:db.execute(insert(LayerFeature),batch)
    if state:state.signature=signature
    else:db.add(SpatialIndexState(key=key,signature=signature))
    db.flush()


def ensure_administrative(db):
    from app.services import administrative as admin
    path=Path(os.environ.get('ADMIN_BOUNDARIES_PATH','/data/admin/中国_县.geojson'))
    signature=f'{path.stat().st_mtime_ns}:{path.stat().st_size}:4490-4326-v1'
    def source():
        for code,(name,geom) in admin.boundaries().items():
            yield {'properties':{'name':name,'code':code},'geometry':mapping(geom)}
    ensure_index(db,'administrative',signature,source)
    return 'administrative'


def ensure_workspace(db,row):
    key=f'workspace:{row.id}'
    def source():
        payload=row.payload
        if payload.get('job') and payload.get('has_geometry'):
            from app.api.fetch import download
            response=download(payload['job'],payload['file'])
            return json.loads(Path(response.path).read_text(encoding='utf-8'))['features']
        return payload.get('features',[])
    ensure_index(db,key,row.checksum,source)
    return key


def bounds(db,key):
    value=db.scalar(select(func.ST_AsGeoJSON(func.ST_Envelope(func.ST_Extent(LayerFeature.geom)))).where(LayerFeature.source==key))
    if not value:return None
    return list(shape(json.loads(value)).bounds)


def area(db,row):
    key=ensure_workspace(db,row)
    geom=db.scalar(select(func.ST_AsGeoJSON(func.ST_UnaryUnion(func.ST_Collect(LayerFeature.geom)))).where(LayerFeature.source==key,func.ST_GeometryType(LayerFeature.geom).in_(['ST_Polygon','ST_MultiPolygon'])))
    if not geom:raise ValueError('该图层没有可用的面范围')
    return json.loads(geom)


def viewport_features(db,key,view):
    region=envelope(view.bbox)
    where=(LayerFeature.source==key,LayerFeature.geom.op('&&')(region),func.ST_Intersects(LayerFeature.geom,region))
    total=db.scalar(select(func.count()).select_from(LayerFeature).where(*where)) or 0
    # Clip before simplifying. Geometry transfer and client work are bounded at every zoom.
    tolerance=max(.0000001,360/(256*2**view.zoom)*.75)
    clipped=func.ST_SimplifyPreserveTopology(func.ST_Intersection(LayerFeature.geom,region),tolerance)
    rows=db.execute(select(LayerFeature.feature_id,LayerFeature.properties,func.ST_AsGeoJSON(clipped,7),func.ST_NPoints(clipped)).where(*where).order_by(LayerFeature.feature_id).limit(view.limit))
    features=[];vertices=0
    for id,properties,raw,count in rows:
        if count>8000 or vertices+count>60000:continue
        geometry=json.loads(raw)
        if not geometry.get('coordinates',geometry.get('geometries')):continue
        vertices+=count
        features.append({'type':'Feature','id':id,'properties':properties,'geometry':geometry})
    return {'type':'FeatureCollection','features':features,'total':total,'truncated':total>len(features),'bbox':list(parse_bbox(view.bbox))}


def administrative_area(db,codes):
    """Resolve parent/child selections with one database dissolve, without loading their polygons."""
    from sqlalchemy import or_
    codes=sorted(set(codes))
    if not codes or any(c!='CN' and (len(c) not in {2,4,6} or not c.isascii() or not c.isdigit()) for c in codes):
        raise ValueError('行政区代码不存在于本地数据中')
    key=ensure_administrative(db)
    column=LayerFeature.properties['code'].astext
    available=list(db.scalars(select(column).where(LayerFeature.source==key)))
    if any(not any(c=='CN' or value.startswith(c) for value in available) for c in codes):
        raise ValueError('行政区代码不存在于本地数据中')
    parents=[c for c in codes if c=='CN' or not any(p=='CN' or c.startswith(p) for p in codes if p!=c)]
    predicate=True if 'CN' in parents else or_(*(column.startswith(c,autoescape=True) for c in parents))
    geom=func.ST_UnaryUnion(func.ST_Collect(LayerFeature.geom))
    raw=db.scalar(select(func.ST_AsGeoJSON(geom,17)).where(LayerFeature.source==key,predicate))
    if not raw:raise ValueError('选择的行政范围为空')
    return json.loads(raw)
