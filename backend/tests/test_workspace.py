import json
from shapely.geometry import shape
from shapely.ops import unary_union
from app.services import administrative as admin
from app.models.spatial import WorkspaceData
from app.api.workspace import insert_collection


def test_local_administrative_tree_and_exact_parent_union(client):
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
