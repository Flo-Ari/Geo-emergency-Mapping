import json
from fastapi.testclient import TestClient
from app.main import app
from app.cli import catalog,allowed_agent,api_call

def test_platform_queue_is_user_owned_claims_once_and_preserves_outcome(client):
    assert client.post('/api/agent/platform/commands',json={'action':'map.reset'}).status_code==401
    client.get('/api/agent/models')
    response=client.post('/api/agent/platform/commands',json={'action':'map.reset'})
    assert response.status_code==201
    id=response.json()['id']
    assert any(t['id']==id for t in client.get('/api/agent/platform/commands').json())
    with TestClient(app) as other:
        other.get('/api/agent/models')
        assert other.get(f'/api/agent/platform/commands/{id}').status_code==404
    assert client.post(f'/api/agent/platform/commands/{id}/claim').status_code==200
    assert client.post(f'/api/agent/platform/commands/{id}/claim').status_code==409
    assert client.post(f'/api/agent/platform/commands/{id}/complete',json={'status':'completed','result':{'ok':True}}).status_code==200
    assert client.get(f'/api/agent/platform/commands/{id}').json()['result']=={'ok':True}
    assert client.get('/api/agent/platform/commands').json()==[]


def test_artifacts_require_owner_and_valid_image_payload(client,monkeypatch,tmp_path):
    from app.agent import platform
    monkeypatch.setattr(platform,'ROOT',tmp_path)
    client.get('/api/agent/models')
    task=client.post('/api/agent/platform/commands',json={'action':'thematic.render'}).json()
    id=task['id'];client.post(f'/api/agent/platform/commands/{id}/claim')
    assert client.post(f'/api/agent/platform/commands/{id}/complete',json={'status':'completed','result':{'image_data':'not-png'}}).status_code==422
    import base64
    image=base64.b64encode(b'\x89PNG\r\n\x1a\n' + b'fixture').decode()
    result=client.post(f'/api/agent/platform/commands/{id}/complete',json={'status':'completed','result':{'title':'测试成果','image_data':'data:image/png;base64,'+image}}).json()['result']
    assert 'image_data' not in result and result['artifact']['title']=='测试成果'
    assert client.get(result['artifact']['url']).status_code==200
    with TestClient(app) as other:
        other.get('/api/agent/models');assert other.get(result['artifact']['url']).status_code==404


def test_cli_catalog_covers_every_route_and_blocks_credential_operations_for_agents():
    entries=catalog(app.openapi())
    operations=[o for paths in app.openapi()['paths'].values() for method,o in paths.items() if method in {'get','post','patch','put','delete'}]
    assert len(entries)==len(operations)
    assert any(v['path']=='/api/tools/disaster' for v in entries.values())
    assert not allowed_agent({'method':'PUT','path':'/api/agent/config'})
    assert not allowed_agent({'method':'POST','path':'/api/agent/chat'})
    for path in ['/api/workspace/drawings','/api/workspace/ranges','/api/workspace/labels']:
        assert not allowed_agent({'method':'POST','path':path})
    assert allowed_agent({'method':'POST','path':'/api/tools/disaster'})
    import httpx
    seen=[]
    def handler(request):seen.append(request);return httpx.Response(200,json={'count':3})
    with httpx.Client(transport=httpx.MockTransport(handler),base_url='http://localhost') as connection:
        assert api_call(connection,{'path':'/api/layers/{id}/bounds','method':'GET'},{'path':{'id':12},'query':{'limit':4}})=={'count':3}
    assert str(seen[0].url)=='http://localhost/api/layers/12/bounds?limit=4'


def test_agent_loop_observes_cli_results_and_returns_real_artifacts(client,monkeypatch):
    from app.agent import provider as agent
    from app.agent import cli_tools
    client.put('/api/agent/config',json={'base_url':'https://models.example/v1','model':'fixture'})
    invoked=[]
    def invoke(request,operation,args):
        invoked.append(operation)
        return {'bounds':[114,30,115,31]} if operation=='workspace.inspect' else {'artifact':{'id':8,'url':'/api/agent/platform/artifacts/8','thumbnail':'/api/agent/platform/artifacts/8','title':'火灾模板'}}
    monkeypatch.setattr(cli_tools,'invoke',invoke)
    responses=[]
    for index,op in enumerate(['workspace.inspect','thematic.template','workspace.inspect']):responses.append({'choices':[{'message':{'role':'assistant','content':None,'tool_calls':[{'id':f't{index}','function':{'name':'platform_tool','arguments':json.dumps({'operation':op,'arguments':{}})}}]}}]})
    responses.append({'choices':[{'message':{'role':'assistant','content':'专题图已完成。'}}]})
    it=iter(responses);monkeypatch.setattr(agent,'call_model',lambda config,payload:next(it))
    reply=client.post('/api/agent/chat',json={'text':'给我火灾专题图模板','bbox':'114,30,115,31'})
    assert reply.status_code==200,reply.text
    assert len(invoked)==3 and reply.json()['artifacts'][0]['id']==8 and len(reply.json()['steps'])==3


def test_browser_run_uses_the_same_cli_bridge_and_rejects_unknown_actions(client,monkeypatch):
    from app.agent import cli_tools
    client.get('/api/agent/models')
    seen=[]
    def invoke(request,operation,arguments):
        assert request.cookies.get('geoinsight_session')
        seen.append((operation,arguments));return {'completed':True}
    monkeypatch.setattr(cli_tools,'invoke',invoke)
    assert client.post('/api/agent/platform/run',json={'action':'map.reset'}).json()=={'completed':True}
    assert seen==[('map.reset',{})]
    assert client.post('/api/agent/platform/run',json={'action':'/bin/sh'}).status_code==422


def test_agent_cannot_restyle_existing_layers_instead_of_redrawing():
    import httpx,pytest
    from app.cli import execute
    requests=[]
    def handler(request):
        requests.append(request.method)
        return httpx.Response(200,json={'status':'completed','result':{'ok':True}} if request.method=='POST' else {'layer.update':'update','layer.paste-style':'paste','layer.labels':'labels','session.manage':'session'})
    with httpx.Client(transport=httpx.MockTransport(handler),base_url='http://localhost') as connection:
        for operation,args in [('layer.update',{'id':-10001,'style':{'stroke':'#f00'}}),('layer.paste-style',{'id':1}),('layer.labels',{'id':1})]:
            with pytest.raises(ValueError,match='临时图层'):execute(connection,operation,args,agent=True)
        assert execute(connection,'session.manage',{'operation':'select','id':'session-uuid'},agent=True)=={'ok':True}
    assert requests==['GET','GET','GET','GET','POST']
