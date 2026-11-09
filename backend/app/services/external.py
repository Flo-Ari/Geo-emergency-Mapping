"""External catalogue and live-report persistence; user uploads are a separate origin."""
import hashlib, json, uuid,re
from datetime import datetime, timezone, timedelta
from sqlalchemy import select, text
from app.models.spatial import ExternalResource, WorkspaceData
from app.services.locations import classify,locate_text
from app.services.raster_assets import create_demo_image,ASSETS,raster_meta

def describe_resource(row):
    return dict(id=row.id,name=row.name,importer=row.importer,resource_type=row.resource_type,origin=row.origin,content=row.content,category=row.category,location=row.location,meta=row.meta,layer_id=row.layer_id,discovered_at=row.discovered_at.isoformat(),imported_at=row.imported_at.isoformat() if row.imported_at else None)

def record_live(db,content,bounds,category=None,origin='operator',name=None,location=None,source_url=None):
    location=location or locate_text(content,bounds)
    row=ExternalResource(key=uuid.uuid4().hex,name=name or content[:60],importer='智能体提交' if origin=='agent' else '平台操作员',resource_type='text',origin=origin,content=content,category=category or classify(content),location=location,meta={'submission_type':'news' if re.match(r'\s*(新闻|快讯)\s*[:：]',content) else 'live',**({'url':source_url} if source_url else {})},discovered_at=datetime.now(timezone.utc))
    db.add(row);db.flush();return row

def ensure_demo(db):
    if db.scalar(select(ExternalResource.id).where(ExternalResource.key=='demo:v1:satellite')):return
    db.execute(text('SELECT pg_advisory_xact_lock(7642084)'))
    if db.scalar(select(ExternalResource.id).where(ExternalResource.key=='demo:v1:satellite')):return
    from app.api.workspace import insert_collection
    create_demo_image();now=datetime.now(timezone.utc)
    samples=[('satellite','武汉遥感灾情演示影像','测绘院（模拟）'),('model','应急安置点三维模型','测绘院（模拟）'),('line','应急通行走廊','交通部门（模拟）'),('polygon','临时救援保障区','应急部门（模拟）'),('point','应急物资集结点','应急部门（模拟）'),('text','现场灾损快报','现场联络组（模拟）')]
    for i,(kind,name,importer) in enumerate(samples):
        location={'name':'武汉市 · 演示位置','longitude':114.30+i*.003,'latitude':30.58,'precision':'模拟坐标'}
        layer=None
        if kind=='satellite':
            for epoch in ('before','after'):
                meta={**raster_meta(ASSETS/f'demo-{epoch}.tif'),'group':'third_party','raster_role':'remote_sensing','synthetic':True,'band_names':['Green','Red','NIR','SWIR'],'default_visible':False}
                candidate=WorkspaceData(name=f'模拟遥感影像（灾{"前" if epoch=="before" else "后"}）',source='测绘院（模拟）· 合成反射率，非真实灾情',checksum='demo:rs:'+epoch,payload={'asset':f'external:demo-{epoch}.tif'},meta=meta);db.add(candidate);db.flush();layer=candidate
        elif kind=='model':
            layer=WorkspaceData(name=name,source=importer,checksum='demo:external:model',payload={},meta={'group':'third_party','kind':'asset-model','model_url':'/models/landmark.gltf','longitude':location['longitude'],'latitude':location['latitude'],'height':0,'bounds':[114.303,30.58,114.303,30.58],'format':'glTF','default_visible':False});db.add(layer);db.flush()
        elif kind in {'line','polygon','point'}:
            coords=[114.31,30.59]
            geometry={'type':'Point','coordinates':coords} if kind=='point' else {'type':'LineString','coordinates':[[114.28,30.57],[114.32,30.59]]} if kind=='line' else {'type':'Polygon','coordinates':[[[114.28,30.56],[114.30,30.56],[114.30,30.58],[114.28,30.58],[114.28,30.56]]]}
            layer,_=insert_collection(db,{'type':'FeatureCollection','features':[{'type':'Feature','geometry':geometry,'properties':{'name':name,'simulated':True}}]},name,importer,'demo:external:'+kind);layer.meta={**layer.meta,'group':'third_party','default_visible':False}
        row=ExternalResource(key='demo:v1:'+kind,name=name,importer=importer,resource_type=kind,origin='demo',content='模拟：汉口沿江低洼道路积水，现场已设置警戒。' if kind=='text' else '外部资源接入演示，非真实事件。',category='damage',location=location,meta={'synthetic':True},layer_id=layer.id if layer else None,discovered_at=now-timedelta(minutes=18-i))
        db.add(row)
    for i,(category,content) in enumerate([('rescue','模拟：救援队已到达江滩集结点，准备转移受困人员。'),('command','模拟指令：保障通道保持畅通，救援车辆在指定区域集结。')]):
        row=record_live(db,content,[114.2,30.5,114.4,30.7],category,origin='demo',location={'name':'武汉演示集结点','longitude':114.30,'latitude':30.58,'precision':'模拟坐标'});row.key='demo:live:'+str(i);row.importer='应急指挥中心（模拟）';row.meta={'synthetic':True}
    db.flush()
