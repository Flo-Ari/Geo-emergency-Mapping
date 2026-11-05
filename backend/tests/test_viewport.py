import json
from sqlalchemy import select,func,text
from shapely.geometry import shape,box
from app.models.spatial import LayerFeature,SpatialIndexState
from app.api.workspace import insert_collection


def test_points_only_in_viewport_with_boundary_and_dateline(client,seeded,session):
    result=client.get('/api/pois',params={'bbox':'114.2,30.5,114.4,30.7'}).json()
    assert result['total']==3
    assert all(box(114.2,30.5,114.4,30.7).covers(shape(f['geometry'])) for f in result['features'])
    assert client.get('/api/pois',params={'bbox':'120,40,121,41'}).json()['features']==[]
    assert client.get('/api/pois',params={'bbox':'170,-10,-170,10'}).json()['features']==[]
    for bbox in ['nan,30,115,31','0,1,0,2','-181,0,1,2','0,2,1,1','bad']:
        assert client.get('/api/pois',params={'bbox':bbox}).status_code==422
    assert client.get('/api/layers/%d/bounds'%seeded.dataset.id).json()['bounds']==[114.2,30.6,114.5,30.61]


def test_vectors_are_spatially_indexed_clipped_bounded_and_stable(client,session):
    raw={'type':'FeatureCollection','features':[
        {'type':'Feature','properties':{'name':name},'geometry':box(*bounds).__geo_interface__}
        for name,bounds in [('穿过视窗',[114,30,116,32]),('窗口外',[120,40,121,41]),('窗口内',[114.5,30.5,114.6,30.6])]]}
    row,_=insert_collection(session,raw,'范围测试','synthetic')
    endpoint=f'/api/workspace/layers/{row.id}/features'
    assert client.get(endpoint).status_code==422
    params={'bbox':'114.4,30.4,114.7,30.7','zoom':14,'limit':10}
    a=client.get(endpoint,params=params)
    assert a.status_code==200,a.text
    result=a.json();assert result['total']==2 and not result['truncated']
    assert [f['id'] for f in result['features']]==[0,2]
    visible=box(114.4,30.4,114.7,30.7)
    assert all(visible.covers(shape(f['geometry'])) for f in result['features'])
    params['limit']=1
    limited=client.get(endpoint,params=params).json();assert limited['total']==2 and limited['truncated'] and len(limited['features'])==1
    params.update({'bbox':'120,40,121,41','limit':10})
    assert client.get(endpoint,params=params).json()['features'][0]['id']==1
    assert session.scalar(select(func.count()).select_from(LayerFeature))==3
    assert session.scalar(select(func.count()).select_from(SpatialIndexState))==1
    assert 'USING gist' in session.scalar(text("SELECT indexdef FROM pg_indexes WHERE indexname='idx_layer_features_geom'"))
    assert client.get(f'/api/workspace/layers/{row.id}/bounds').json()['bounds']==[114,30,121,41]


def test_administrative_geometry_is_lazy_and_only_intersects_the_view(client,session):
    assert client.get('/api/workspace/layers').status_code==200
    assert session.scalar(select(func.count()).select_from(SpatialIndexState))==0
    assert client.get('/api/administrative/features').status_code==422
    params={'bbox':'114.28,30.55,114.35,30.62','zoom':12,'limit':100}
    response=client.get('/api/administrative/features',params=params)
    assert response.status_code==200,response.text
    result=response.json();assert 0<len(result['features'])<30
    assert all(box(114.28,30.55,114.35,30.62).covers(shape(f['geometry'])) for f in result['features'])
    assert session.scalar(select(func.count()).select_from(SpatialIndexState))==1
    empty=client.get('/api/administrative/features',params={**params,'bbox':'0,0,1,1'}).json()
    assert empty['features']==[]


def test_fetch_uses_full_server_layer_geometry_not_the_viewport_clip(client,session,monkeypatch,tmp_path):
    from app.api import fetch
    polygon=box(114,30,116,32)
    row,_=insert_collection(session,{'type':'FeatureCollection','features':[{'type':'Feature','geometry':polygon.__geo_interface__,'properties':{}}]},'完整裁剪范围','synthetic')
    monkeypatch.setattr(fetch,'RUNTIME',tmp_path)
    captured=[]
    monkeypatch.setattr(fetch.manager,'create',lambda body:captured.append(body) or {'id':'viewport-fetch','status':'queued'})
    response=client.post('/api/fetch/jobs',json={'datasets':['medical'],'layer_id':row.id})
    assert response.status_code==201,response.text
    assert shape(json.loads(__import__('pathlib').Path(captured[0]['area']).read_text())).equals(polygon)
    assert client.post('/api/fetch/jobs',json={'datasets':['medical'],'layer_id':row.id,'admin_codes':['42']}).status_code==422


def test_layer_list_does_not_load_payload_geometry(client,session):
    from sqlalchemy import event
    row,_=insert_collection(session,{'type':'FeatureCollection','features':[{'type':'Feature','properties':{},'geometry':box(1,1,2,2).__geo_interface__}]},'元数据','synthetic')
    session.expire_all();queries=[]
    def capture(conn,cursor,statement,params,context,executemany):queries.append(statement)
    connection=session.connection();event.listen(connection,'before_cursor_execute',capture)
    try:result=client.get('/api/workspace/layers')
    finally:event.remove(connection,'before_cursor_execute',capture)
    assert result.status_code==200
    assert result.json()[0]['bounds']==[1,1,2,2]
    assert all('workspace_data.payload' not in sql for sql in queries)
