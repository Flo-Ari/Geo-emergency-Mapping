import json
from datetime import datetime,timezone,timedelta
from pathlib import Path
import numpy as np
import pytest
import rasterio
from rasterio.transform import from_bounds
from sqlalchemy import select
from app.models.spatial import WorkspaceData,ExternalResource
from app.services import raster_assets,external,disaster,news
from app.services.external import record_live

@pytest.fixture
def rasters(tmp_path,monkeypatch):
    monkeypatch.setattr(raster_assets,'ASSETS',tmp_path)
    monkeypatch.setattr(external,'ASSETS',tmp_path)
    from app.api import external as external_api
    monkeypatch.setattr(external_api,'ASSETS',tmp_path)
    external.create_demo_image()
    pop=tmp_path/'population.tif'
    with rasterio.open(pop,'w',driver='GTiff',width=20,height=20,count=1,dtype='float32',crs='EPSG:4326',transform=from_bounds(114.2,30.48,114.4,30.68,20,20),nodata=-9999) as dst:dst.write(np.full((1,20,20),100,dtype='float32'))
    monkeypatch.setattr(disaster,'POPULATION',pop)
    return tmp_path

@pytest.fixture
def image_layers(session,rasters):
    rows=[]
    for epoch in ('before','after'):
        row=WorkspaceData(name=epoch,source='test synthetic',checksum='test:'+epoch,payload={'asset':'external:demo-'+epoch+'.tif'},meta={**raster_assets.raster_meta(rasters/f'demo-{epoch}.tif'),'group':'third_party','synthetic':True,'raster_role':'remote_sensing'})
        session.add(row);session.flush();rows.append(row)
    return rows

def test_external_requires_token_and_keeps_user_layers_distinct(client,admin_headers,session):
    body={'name':'应急点','importer':'测绘院','resource_type':'point','collection':{'type':'FeatureCollection','features':[{'type':'Feature','geometry':{'type':'Point','coordinates':[114.3,30.58]},'properties':{'name':'物资点'}}]}}
    assert client.post('/api/external/resources',json=body).status_code==401
    response=client.post('/api/external/resources',json=body,headers=admin_headers)
    assert response.status_code==201,response.text
    item=response.json();assert item['resource_type']=='point' and item['importer']=='测绘院' and item['imported_at']
    layer=session.get(WorkspaceData,item['layer_id']);assert layer.meta['group']=='third_party'
    assert client.post('/api/external/resources',json={'name':'未定位通报','importer':'测绘院','resource_type':'text','content':'现场信息待确认'},headers=admin_headers).status_code==422
    body['resource_type']='polygon';assert client.post('/api/external/resources',json=body,headers=admin_headers).status_code==422

def test_manual_agent_and_third_party_text_share_live_store(client,admin_headers):
    box='114.2,30.5,114.4,30.7'
    response=client.post('/api/external/live',json={'bbox':box,'content':'救援：武汉市应急队已到达','category':'rescue','longitude':114.3,'latitude':30.58});assert response.status_code==201
    assert response.json()['category']=='rescue' and response.json()['location']['precision']=='用户指定坐标'
    response=client.post('/api/external/interpret',json={'bbox':box,'content':'实况：武汉市救援队已经转移人员'});assert response.status_code==200
    assert response.json()['record']['origin']=='agent'
    assert client.post('/api/external/interpret',json={'bbox':box,'content':'医院'}).json()['record'] is None
    assert client.post('/api/external/interpret',json={'bbox':box,'content':'查询武汉最新新闻'}).json()['record'] is None
    assert client.post('/api/external/interpret',json={'bbox':box,'content':'武汉发生水灾了吗？'}).json()['record'] is None

@pytest.mark.parametrize('hazard,threshold',[('flood',.2),('fire',.27),('earthquake',.35)])
def test_actual_masks_area_population_and_user_polygon(client,image_layers,hazard,threshold):
    before,after=image_layers
    response=client.post('/api/tools/disaster',json={'image_id':after.id,'reference_id':before.id,'hazard':hazard,'bbox':'114.2,30.48,114.4,30.68','threshold':threshold})
    assert response.status_code==200,response.text
    data=response.json();assert data['pixel_count']>0 and data['area_m2']>0 and data['population']>0
    assert data['population']<=40000 and data['synthetic'] is True and data['screening_only'] is True
    assert data['population_coverage']==1 and data['layer']['group']=='user'
    assert data['layer']['range'] is True
    assert client.post('/api/tools/disaster',json={'image_id':after.id,'hazard':'earthquake','bbox':'114.2,30.48,114.4,30.68'}).status_code==422

def test_population_weights_partial_cells(rasters):
    from shapely.geometry import box
    result=disaster.population_in_geometry(box(114.2,30.48,114.205,30.485),rasters/'population.tif')
    assert result['population']==pytest.approx(25,abs=.01)
    assert result['population_coverage']==1

def test_measure_geodesic_and_polygon_without_creating_layers(client,session):
    before=list(session.scalars(select(WorkspaceData.id)))
    result=client.post('/api/tools/measure',json={'kind':'distance','coordinates':[[0,0],[1,0]]})
    assert result.status_code==200 and result.json()['meters']==pytest.approx(111319.49,abs=.1)
    result=client.post('/api/tools/measure',json={'kind':'area','coordinates':[[114.2,30.5],[114.3,30.5],[114.3,30.6],[114.2,30.6]]})
    assert 1e7<result.json()['square_meters']<2e8
    assert list(session.scalars(select(WorkspaceData.id)))==before
    assert client.post('/api/tools/measure',json={'kind':'distance','coordinates':[[999,0],[1,0]]}).status_code==422

def test_real_news_cursor_batches_ten_and_no_duplicates(client,session,monkeypatch):
    now=datetime.now(timezone.utc);calls=[]
    def provider(place,before=None):
        calls.append(before)
        return [{'title':f'武汉地理新闻 {i}','content':f'来源摘要 {i}'+(' 坐标：114.32,30.6' if i==0 else ''),'url':f'https://example.org/news/{i}','image':'','date':now-timedelta(minutes=i),'source':'test source','provider':'fixture'} for i in range(25)]
    monkeypatch.setattr(news,'provider',provider);news._cache.clear()
    first=client.get('/api/external/news',params={'bbox':'114.2,30.5,114.4,30.7'});assert first.status_code==200,first.text
    data=first.json();assert len(data['items'])==10 and data['next']
    assert data['items'][0]['location']['precision']=='原文坐标' and data['items'][0]['location']['longitude']==114.32
    second=client.get('/api/external/news',params={'bbox':'114.2,30.5,114.4,30.7','cursor':data['next']}).json()
    assert len(second['items'])==10
    assert not set(r['id'] for r in data['items'])&set(r['id'] for r in second['items'])
    assert news.safe_url('javascript:alert(1)')==''

def test_third_party_raster_upload_validates_then_creates_real_layer(client,admin_headers,rasters,session):
    metadata={'name':'遥感导入样本','importer':'测绘院','resource_type':'satellite','discovered_at':datetime.now(timezone.utc).isoformat()}
    with (rasters/'demo-after.tif').open('rb') as file:
        response=client.post('/api/external/upload',headers=admin_headers,data={'metadata':json.dumps(metadata)},files={'file':('image.tif',file,'image/tiff')})
    assert response.status_code==201,response.text
    row=session.get(WorkspaceData,response.json()['layer_id']);assert row.meta['bands']==4 and row.meta['group']=='third_party' and row.meta['raster_role']=='remote_sensing'
    assert raster_assets.asset_path(row).is_file()
    response=client.post('/api/external/upload',headers=admin_headers,data={'metadata':json.dumps(metadata)},files={'file':('bad.tif',b'not raster','image/tiff')})
    assert response.status_code==422

def test_model_situation_tool_stores_the_original_user_report(client,session,monkeypatch):
    from app.agent import provider as agent
    client.put('/api/agent/config',json={'base_url':'https://models.example/v1','model':'fixture','protocol':'chat'})
    replies=iter([{'choices':[{'message':{'role':'assistant','content':None,'tool_calls':[{'id':'call_report','type':'function','function':{'name':'record_situation','arguments':'{"category":"rescue"}'}}]}}]},{'choices':[{'message':{'role':'assistant','content':'已记录救援实况。'}}]}])
    payloads=[]
    def call(config,payload):payloads.append(payload);return next(replies)
    monkeypatch.setattr(agent,'call_model',call)
    original='实况：武汉市救援队已到达。坐标：114.3,30.58'
    response=client.post('/api/agent/chat',json={'text':original,'bbox':'114.2,30.5,114.4,30.7','history':[]})
    assert response.status_code==200,response.text
    record=response.json()['resource'];assert record['content']==original and record['origin']=='agent' and record['category']=='rescue'
    assert record['location']['precision']=='原文坐标'
    assert {v['function']['name'] for v in payloads[0]['tools']}=={'query_pois','record_situation','nearby_news','platform_tool','platform_schema'}


def test_live_and_event_pagination_follow_times_not_insertion_ids(client,session):
    # A newly imported historical report must not precede a newer observed report.
    external.ensure_demo(session)
    now=datetime.now(timezone.utc)
    rows=[]
    for index,days in enumerate((0,2,1)):
        row=ExternalResource(key=f'time-order-{index}',name=f'时间排序 {index}',importer='test',resource_type='text',origin='external',content='测试实况',category='damage',location={'name':'test','longitude':114.3,'latitude':30.58,'precision':'test'},meta={},discovered_at=now-timedelta(days=days),imported_at=now-timedelta(days=days))
        session.add(row);session.flush();rows.append(row)
    expected=[rows[0].id,rows[2].id,rows[1].id]
    for endpoint in ('/api/external/live','/api/external/resources'):
        params={'limit':1,'bbox':'114.29,30.57,114.31,30.59'}
        actual=[]
        while len(actual)<3:
            data=client.get(endpoint,params=params).json()
            actual.extend(item['id'] for item in data['items'] if item['id'] in expected)
            if not data['next']:break
            params['before']=data['next']
        assert actual==expected
