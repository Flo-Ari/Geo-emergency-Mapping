import json
from shapely.geometry import shape
from shapely.ops import unary_union
from app.services import administrative as admin
from app.models.spatial import WorkspaceData
from app.api.workspace import insert_collection


def test_drawing_types_and_independent_text_layers_persist(client):
    point={'type':'FeatureCollection','features':[{'type':'Feature','geometry':{'type':'Point','coordinates':[114.3,30.6]},'properties':{'name':'救援车'}}]}
    first=client.post('/api/workspace/drawings',json={'kind':'point','collection':point,'used_names':[]})
    assert first.status_code==201 and first.json()['geometry_type']=='Point'
    second=client.post('/api/workspace/drawings',json={'kind':'text','collection':point,'used_names':[]})
    assert second.status_code==201 and second.json()['geometry_type']=='Text'
    assert second.json()['group']=='user' and not second.json()['range']
    labels=client.post('/api/workspace/labels',json={'source':-10000-first.json()['id'],'name':'救援车文字'})
    assert labels.status_code==201 and labels.json()['annotation_source']==-10000-first.json()['id']
    result=client.get(f"/api/workspace/layers/{labels.json()['id']}/features",params={'bbox':'114,30,115,31','zoom':14,'limit':100})
    assert result.status_code==200 and result.json()['features'][0]['properties']['name']=='救援车'
    assert result.json()['features'][0]['properties']['__text'] is True
    downloaded=client.get(f"/api/workspace/layers/{labels.json()['id']}/download").json()
    assert downloaded['type']=='FeatureCollection' and len(downloaded['features'])==1
    assert client.get(f"/api/workspace/layers/{labels.json()['id']}/features",params={'bbox':'115,30,116,31','zoom':14,'limit':100}).json()['features']==[]
    assert client.post('/api/workspace/drawings',json={'kind':'line','collection':point,'used_names':[]}).status_code==422
    assert client.post('/api/workspace/labels',json={'source':-10000-second.json()['id'],'name':'无效'}).status_code==422


def test_labels_for_poi_layers_remain_viewport_bounded(client,seeded):
    response=client.post('/api/workspace/labels',json={'source':seeded.dataset.id if hasattr(seeded,'dataset') else seeded.id,'name':'设施文字'})
    assert response.status_code==201
    result=client.get(f"/api/workspace/layers/{response.json()['id']}/features",params={'bbox':'114.25,30.55,114.35,30.65','limit':100,'zoom':14})
    assert result.status_code==200
    assert all(114.25<=f['geometry']['coordinates'][0]<=114.35 for f in result.json()['features'])


def test_local_administrative_tree_and_exact_parent_union(client,monkeypatch):
    root=client.get('/api/administrative/tree').json()
    assert root['name']=='中国' and len(root['children'])==34
    hubei=next(n for n in root['children'] if n['code']=='42')
    wuhan=next(n for n in hubei['children'] if n['code']=='4201')
    assert wuhan['name']=='武汉市' and len(wuhan['children'])==13
    assert any(n['name']=='洪山区' for n in wuhan['children'])
    response=client.post('/api/administrative/resolve',json={'codes':['4201']})
    assert response.status_code==200
    actual=shape(response.json()['features'][0]['geometry'])
    expected=unary_union([g for c,(_,g) in admin.boundaries().items() if c.startswith('4201')])
    assert actual.equals(expected)
    country=shape(admin.resolve_codes(('CN',)))
    province=shape(admin.resolve_codes(('42',)))
    assert country.is_valid and province.is_valid
    assert expected.difference(country).area<1e-8 and expected.difference(province).area<1e-8
    assert client.post('/api/administrative/resolve',json={'codes':[]}).status_code==422
    assert client.post('/api/administrative/resolve',json={'codes':['../42']}).status_code==422
    with monkeypatch.context() as patch:
        patch.setattr(admin,'resolve_codes',lambda *args: (_ for _ in ()).throw(AssertionError('行政区融合不应回到 Python')))
        sql_result=client.post('/api/administrative/resolve',json={'codes':['4201','420102']})
        assert sql_result.status_code==200 and shape(sql_result.json()['features'][0]['geometry']).equals(expected)


def test_ranges_have_unique_names_real_geojson_and_independent_feature_ids(client,polygon):
    first=client.post('/api/workspace/ranges',json=polygon)
    second=client.post('/api/workspace/ranges',json=polygon)
    assert first.status_code==second.status_code==201
    a,b=first.json(),second.json()
    assert a['name']=='范围1' and b['name']=='范围2' and a['id']!=b['id']
    assert a['range'] and a['has_geometry']
    content=client.get(f"/api/workspace/layers/{a['id']}/download")
    assert content.headers['content-type'].startswith('application/geo+json')
    assert shape(content.json()['features'][0]['geometry']).equals(shape(polygon))
    assert len(client.get('/api/workspace/layers').json())==2
    assert client.get('/api/workspace/layers/999999/features',params={'bbox':'114,30,115,31'}).status_code==404
    assert client.post('/api/workspace/ranges',json={'type':'Point','coordinates':[114,30]}).status_code==422


def test_polygon_upload_requires_auth_and_validates_geometry(client,polygon,admin_headers):
    raw={'type':'FeatureCollection','features':[{'type':'Feature','geometry':polygon,'properties':{'name':'测试范围'}}]}
    args=dict(data={'name':'上传范围','source':'synthetic'},files={'file':('range.geojson',json.dumps(raw).encode(),'application/geo+json')})
    assert client.post('/api/workspace/imports',**args).status_code==401
    response=client.post('/api/workspace/imports',headers=admin_headers,**args)
    assert response.status_code==200 and response.json()['dataset']['range']
    assert client.post('/api/workspace/imports',headers=admin_headers,**args).json()['duplicate']
    raw['features'][0]['geometry']['coordinates'][0][0]=[200,30]
    args['files']['file']=('bad.geojson',json.dumps(raw).encode(),'application/geo+json')
    assert client.post('/api/workspace/imports',headers=admin_headers,**args).status_code==422


def test_fetch_accepts_admin_multipolygon_without_relaxing_poi_query(client,monkeypatch,tmp_path):
    from app.api import fetch
    monkeypatch.setattr(fetch,'RUNTIME',tmp_path)
    captured=[]
    monkeypatch.setattr(fetch.manager,'create',lambda request:captured.append(request) or {'id':'test','status':'queued'})
    response=client.post('/api/fetch/jobs',json={'datasets':['medical'],'admin_codes':['4201']})
    assert response.status_code==201
    geometry=json.loads(open(captured[0]['area']).read())
    assert shape(geometry).equals(shape(admin.resolve_codes(('4201',))))
    assert client.post('/api/fetch/jobs',json={'datasets':['medical'],'admin_codes':['not-a-code']}).status_code==422
    assert client.post('/api/analysis/within',json={'geometry':{'type':'Polygon','coordinates':[[[100,20],[110,20],[110,30],[100,20]]]}}).status_code==422


def test_acquisition_layers_are_idempotent_metadata_before_local_archive(client,session,tmp_path,monkeypatch,polygon):
    from app.api import fetch
    from sqlalchemy import select
    path=tmp_path/'area.geojson'
    path.write_text(json.dumps({'type':'FeatureCollection','features':[{'type':'Feature','geometry':polygon,'properties':{'name':'采集面'}}]}))
    monkeypatch.setitem(fetch.manager.jobs,'test-workspace',{'id':'test-workspace','status':'completed','output':str(tmp_path),'files':['area.geojson']})
    assert client.post('/api/workspace/fetch/test-workspace').status_code==200
    assert client.post('/api/workspace/fetch/test-workspace').status_code==200
    rows=client.get('/api/workspace/layers').json();assert len(rows)==1 and rows[0]['range']
    assert 'features' not in session.scalar(select(WorkspaceData)).payload
    result=client.get(f"/api/workspace/layers/{rows[0]['id']}/features",params={'bbox':'114,30,115,31'}).json()
    assert shape(result['features'][0]['geometry']).equals(shape(polygon))
    assert client.get(f"/api/workspace/layers/{rows[0]['id']}/download").content==path.read_bytes()


def test_fetched_raster_preview_is_bounded_and_does_not_replace_original(client,tmp_path,monkeypatch):
    import numpy as np
    import rasterio
    from rasterio.transform import from_origin
    from rasterio.io import MemoryFile
    from app.api import fetch
    path=tmp_path/'dem.tif'
    with rasterio.open(path,'w',driver='GTiff',height=4,width=5,count=1,dtype='float32',crs='EPSG:4326',transform=from_origin(114,31,.01,.01),nodata=-9999) as dest:dest.write(np.arange(20,dtype='float32').reshape(4,5),1)
    monkeypatch.setitem(fetch.manager.jobs,'test-raster',{'id':'test-raster','status':'completed','output':str(tmp_path),'files':['dem.tif']})
    assert client.post('/api/workspace/fetch/test-raster').status_code==200
    layer=client.get('/api/workspace/layers').json()[0]
    assert layer['bounds']==[114,30.96,114.05,31]
    image=client.get(f"/api/workspace/layers/{layer['id']}/preview",params={'bbox':'114,30.96,114.05,31'})
    assert image.status_code==200 and image.headers['content-type']=='image/png'
    with MemoryFile(image.content) as file,file.open() as src:assert src.count==4 and max(src.width,src.height)<=768
    assert client.get(f"/api/workspace/layers/{layer['id']}/download").content==path.read_bytes()


def test_freehand_drawing_keeps_sampled_vertices_and_uses_its_own_name_sequence(client):
    coordinates=[[114.3,30.58],[114.301,30.581],[114.303,30.5805]]
    collection={'type':'FeatureCollection','features':[{'type':'Feature','properties':{},'geometry':{'type':'LineString','coordinates':coordinates}}]}
    response=client.post('/api/workspace/drawings',json={'kind':'freehand','collection':collection,'used_names':['手绘线1']})
    assert response.status_code==201
    layer=response.json()
    assert layer['name']=='手绘线2' and layer['geometry_type']=='LineString' and not layer['bezier']
    content=client.get(f"/api/workspace/layers/{layer['id']}/download").json()
    assert content['features'][0]['geometry']['coordinates']==coordinates
    curve=client.post('/api/workspace/drawings',json={'kind':'bezier','collection':collection,'used_names':[]})
    assert curve.status_code==201 and curve.json()['name']=='曲线1'
