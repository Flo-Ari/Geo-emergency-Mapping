import json
from pathlib import Path
from app.agent import provider as agent
from app.api import fetch

def configure(client, **extra):
    return client.put('/api/agent/config',json={'base_url':'https://models.example/v1','model':'test-model','api_key':'synthetic-test-key',**extra})

def test_model_config_is_scoped_and_key_never_echoed(client):
    initial=client.get('/api/agent/config')
    assert not initial.json()['configured']
    response=configure(client)
    assert response.status_code==200
    assert 'synthetic-test-key' not in response.text
    assert client.cookies.get('geoinsight_session')
    assert 'httponly' in initial.headers['set-cookie'].lower()
    assert 'strict' in initial.headers['set-cookie'].lower()
    assert client.get('/api/agent/config').json()['model']=='test-model'
    assert client.post('/api/agent/logout').status_code==200
    assert client.post('/api/agent/chat',json={'text':'医院'}).status_code==409
    assert client.get('/api/agent/config').json()['configured']

def test_model_endpoint_rejects_credential_urls_and_requires_new_host_key(client,session):
    assert configure(client,base_url='https://user:password@models.example/v1').status_code==422
    assert configure(client,base_url='file:///etc/passwd').status_code==422
    assert configure(client).status_code==200
    assert configure(client,base_url='https://other.example/v1',api_key=None).status_code==200
    from app.services import user_models
    from app.models.spatial import UserModel
    row=session.get(UserModel,client.get('/api/agent/config').json()['id'])
    assert user_models.decrypt(row.encrypted_key)==''

def test_model_tool_calls_query_real_postgis(client,seeded,monkeypatch):
    configure(client)
    calls=[]
    def model(config,payload):
        calls.append(payload)
        if len(calls)==1:return {'choices':[{'message':{'role':'assistant','content':None,'tool_calls':[{'id':'call1','type':'function','function':{'name':'query_pois','arguments':json.dumps({'category':'医院'})}}]}}]}
        result=json.loads(payload['messages'][-1]['content'])
        assert result['total']>=2
        assert result['features'][0]['category']=='医院'
        return {'choices':[{'message':{'role':'assistant','content':'已查询到真实医院点位。'}}]}
    monkeypatch.setattr(agent,'call_model',model)
    response=client.post('/api/agent/chat',json={'text':'查询医院'})
    assert response.status_code==200
    assert response.json()['result']['total']>=2
    assert len(calls)==2
    assert calls[0]['reasoning_effort']=='medium'

def test_responses_protocol_and_reasoning(client,monkeypatch):
    configure(client,protocol='responses',send_reasoning=True)
    def model(config,payload):
        assert payload['reasoning']=={'effort':'high'}
        assert payload['store'] is False
        return {'output':[{'type':'message','content':[{'type':'output_text','text':'你好'}]}]}
    monkeypatch.setattr(agent,'call_model',model)
    result=client.post('/api/agent/chat',json={'text':'你好','effort':'high'})
    assert result.status_code==200 and result.json()['text']=='你好'

def test_acquisition_reuses_validated_map_polygon(client,polygon,tmp_path,monkeypatch):
    monkeypatch.setattr(fetch,'RUNTIME',tmp_path/'runtime')
    monkeypatch.setattr(fetch,'DATA',tmp_path/'data')
    saved={}
    def create(body):saved.update(body);return {'id':'example','status':'queued'}
    monkeypatch.setattr(fetch.manager,'create',create)
    assert client.post('/api/fetch/jobs',json={'datasets':['dem']}).status_code==422
    response=client.post('/api/fetch/jobs',json={'datasets':['dem','dem'],'geometry':polygon})
    assert response.status_code==201
    assert saved['datasets']==['dem']
    assert json.loads(Path(saved['area']).read_text())==polygon
    assert Path(saved['output']).is_relative_to(tmp_path/'data')
    invalid={**polygon,'coordinates':[[[0,0],[1,1],[1,0],[0,1],[0,0]]]}
    assert client.post('/api/fetch/jobs',json={'datasets':['dem'],'geometry':invalid}).status_code==422

def test_fetch_catalog_and_source_validation(client):
    catalog=client.get('/api/fetch/catalog').json()
    assert len(catalog['datasets'])==8
    assert client.post('/api/fetch/jobs',json={'datasets':['unknown']}).status_code==422
    assert client.post('/api/fetch/jobs',json={'datasets':['events'],'event_codes':['../secret']}).status_code==422
    assert client.post('/api/fetch/jobs',json={'datasets':['events'],'output':'/tmp'}).status_code==422

def test_fetch_only_serves_task_owned_products_without_logs(client,tmp_path,monkeypatch):
    (tmp_path/'result.tif').write_bytes(b'test raster')
    (tmp_path/'private.txt').write_text('not a product')
    monkeypatch.setitem(fetch.manager.jobs,'test-product',{'id':'test-product','status':'completed','datasets':['dem'],'output':str(tmp_path),'files':['result.tif'],'completed':['dem'],'failed':[]})
    details=client.get('/api/fetch/jobs/test-product').json()
    assert 'log' not in details and 'output' not in details
    assert client.get('/api/fetch/jobs/test-product/download/result.tif').content==b'test raster'
    assert client.get('/api/fetch/jobs/test-product/download/private.txt').status_code==404
    assert client.get('/api/fetch/jobs/test-product/download/%2E%2E/private.txt').status_code==404
