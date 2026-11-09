import hashlib,importlib.util,io,json,tarfile
from pathlib import Path
from app.services import range_analysis
from app.api.workspace import insert_collection
from app.services.disaster import geodesic_area
from shapely.geometry import shape


def test_source_counts_use_original_geometry_and_include_boundary(client,session,seeded,polygon,monkeypatch):
    row,_=insert_collection(session,{'type':'FeatureCollection','features':[{'type':'Feature','geometry':polygon,'properties':{}}]},'矩形范围1','测试')
    line={'type':'LineString','coordinates':[[114.1,30.6],[114.5,30.6]]}
    other,_=insert_collection(session,{'type':'FeatureCollection','features':[{'type':'Feature','geometry':line,'properties':{}}]},'跨界道路','测试')
    monkeypatch.setattr(range_analysis,'population_in_geometry',lambda g,path=None:{'population':123.45,'population_coverage':1,'population_method':'fixture'})
    response=client.post('/api/tools/range-analysis',json={'range_layer_id':-10000-row.id,'target_layer_ids':[seeded.dataset.id,-10000-other.id,seeded.dataset.id]})
    assert response.status_code==200,response.text
    result=response.json();assert result['population']==123.45
    assert abs(result['area_m2']-geodesic_area(shape(polygon)))<.01
    assert [r['feature_count'] for r in result['layers']]==[3,1]
    assert [r['fully_within'] for r in result['layers']]==[3,0]


def test_population_failure_does_not_replace_counts_with_zero(client,session,seeded,polygon,monkeypatch):
    row,_=insert_collection(session,{'type':'FeatureCollection','features':[{'type':'Feature','geometry':polygon,'properties':{}}]},'范围','测试')
    def unavailable(*a):raise ValueError('人口栅格不可用')
    monkeypatch.setattr(range_analysis,'population_in_geometry',unavailable)
    result=client.post('/api/tools/range-analysis',json={'range_layer_id':-10000-row.id,'target_layer_ids':[seeded.dataset.id]}).json()
    assert result['population'] is None and result['warning']=='人口栅格不可用'
    assert result['layers'][0]['feature_count']==3
    assert client.post('/api/tools/range-analysis',json={'range_layer_id':seeded.dataset.id}).status_code==422
    assert client.post('/api/tools/range-analysis',json={'range_layer_id':-10999999}).status_code==422


def test_range_names_are_independent_by_shape_and_reuse_released_numbers(client,polygon):
    names=[]
    for kind,label in [('circle','圆形'),('rectangle','矩形'),('polygon','自定义'),('circle','圆形')]:
        response=client.post('/api/workspace/ranges',json=polygon,params=[('shape_type',kind)]+[('used_names',n) for n in names])
        assert response.status_code==201,response.text
        names.append(response.json()['name'])
    assert names==['圆形范围1','矩形范围1','自定义范围1','圆形范围2']
    response=client.post('/api/workspace/ranges',json=polygon,params={'shape_type':'circle','used_names':['矩形范围1','自定义范围1','圆形范围2']})
    assert response.json()['name']=='圆形范围1'


def loader():
    spec=importlib.util.spec_from_file_location('download_seed',Path(__file__).parents[1]/'scripts/download_seed.py');module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);return module


def test_seed_checks_hashes_and_rejects_unsafe_archives(tmp_path):
    module=loader();archive=tmp_path/'seed.tar.gz';content=b'synthetic seed';name='poi/sample.json'
    with tarfile.open(archive,'w:gz') as tar:
        info=tarfile.TarInfo(name);info.size=len(content);tar.addfile(info,io.BytesIO(content))
    manifest={'sha256':hashlib.sha256(archive.read_bytes()).hexdigest(),'files':[{'path':name,'bytes':len(content),'sha256':hashlib.sha256(content).hexdigest()}]}
    root=tmp_path/'out';root.mkdir();module.install(archive,root,manifest);assert (root/name).read_bytes()==content
    import pytest
    with pytest.raises(ValueError,match='SHA256'):module.install(archive,root,{**manifest,'sha256':'invalid'})
    malicious=tmp_path/'evil.tar.gz'
    with tarfile.open(malicious,'w:gz') as tar:
        info=tarfile.TarInfo('../escaped');info.size=len(content);tar.addfile(info,io.BytesIO(content))
    manifest={'sha256':hashlib.sha256(malicious.read_bytes()).hexdigest(),'files':[{'path':'../escaped','bytes':len(content),'sha256':hashlib.sha256(content).hexdigest()}]}
    with pytest.raises(ValueError,match='无效'):module.install(malicious,root,manifest)
    assert not (tmp_path/'escaped').exists()


def test_area_is_zero_for_a_polygon_touching_only_the_range_boundary(client,session,polygon,monkeypatch):
    area,_=insert_collection(session,{'type':'FeatureCollection','features':[{'type':'Feature','geometry':polygon,'properties':{}}]},'范围','测试范围')
    touching={'type':'Polygon','coordinates':[[[114.4,30.5],[114.5,30.5],[114.5,30.7],[114.4,30.7],[114.4,30.5]]]}
    target,_=insert_collection(session,{'type':'FeatureCollection','features':[{'type':'Feature','geometry':touching,'properties':{}}]},'相邻地块','测试图层')
    monkeypatch.setattr(range_analysis,'population_in_geometry',lambda *a:{'population':0,'population_coverage':1,'population_method':'fixture'})
    response=client.post('/api/tools/range-analysis',json={'range_layer_id':-10000-area.id,'target_layer_ids':[-10000-target.id]})
    assert response.status_code==200,response.text
    assert response.json()['layers'][0]['feature_count']==1
    assert response.json()['layers'][0]['fully_within']==0
    assert response.json()['layers'][0]['area_m2']==0
