from sqlalchemy import select
from app.models.spatial import UserModel,UserAccount
from app.services import user_models
from app.agent import provider as agent


def save(client,**extra):
    return client.put('/api/agent/config',json={'base_url':'https://models.example/v1','model':'first','api_key':'synthetic-only-key',**extra})

def test_model_list_crud_encryption_and_ownership(client,session,tmp_path,monkeypatch):
    monkeypatch.setattr(user_models,'KEY_FILE',tmp_path/'users'/'key.bin')
    first=save(client).json();second=save(client,model='second').json()
    assert first['id']!=second['id']
    rows=client.get('/api/agent/models').json();assert len(rows['items'])==2
    assert 'synthetic-only-key' not in str(rows)
    stored=session.get(UserModel,first['id']);assert stored.encrypted_key!='synthetic-only-key'
    assert user_models.decrypt(stored.encrypted_key)=='synthetic-only-key'
    assert (tmp_path/'users'/'key.bin').stat().st_mode&0o777==0o600
    assert save(client,id=first['id'],model='renamed',api_key=None).json()['id']==first['id']
    assert user_models.decrypt(stored.encrypted_key)=='synthetic-only-key'
    assert client.post(f"/api/agent/models/{second['id']}/activate").json()['model']=='second'
    assert client.delete(f"/api/agent/models/{second['id']}").json()['id']==first['id']
    client.cookies.clear()
    assert client.get('/api/agent/models').json()['items']==[]
    assert client.post(f"/api/agent/models/{first['id']}/activate").status_code==404
    assert client.delete(f"/api/agent/models/{first['id']}").status_code==404


def test_account_login_restores_configs_after_logout_and_a_new_browser(client,session,tmp_path,monkeypatch):
    monkeypatch.setattr(user_models,'KEY_FILE',tmp_path/'key.bin')
    first=save(client).json()
    account={'username':'emergency_test','password':'synthetic-password-123'}
    assert client.post('/api/agent/account/register',json=account).status_code==201
    assert client.post('/api/agent/logout').status_code==200
    assert client.post('/api/agent/chat',json={'text':'hi'}).status_code==409
    client.cookies.clear()
    assert client.get('/api/agent/models').json()['items']==[]
    assert client.post('/api/agent/account/login',json={**account,'password':'wrong-password'}).status_code==401
    response=client.post('/api/agent/account/login',json=account);assert response.status_code==200
    assert 'Max-Age=315360000' in response.headers['set-cookie']
    assert client.get('/api/agent/config').json()['id']==first['id']
    row=session.scalar(select(UserAccount).where(UserAccount.username==account['username']))
    assert account['password'] not in row.password_hash
    assert user_models.verify(account['password'],row.password_hash)


def test_reasoning_is_automatic_and_unsupported_optional_parameters_are_remembered(client,session,monkeypatch):
    import httpx
    from types import SimpleNamespace
    first=save(client,model='gpt-5-test').json();assert first['send_reasoning']
    payloads=[]
    class ModelClient:
        def __init__(self,*args,**kwargs):pass
        def __enter__(self):return self
        def __exit__(self,*args):pass
        def post(self,url,headers,json):
            payloads.append(json)
            return httpx.Response(400,json={'error':'reasoning_effort unsupported'},request=httpx.Request('POST',url)) if 'reasoning_effort' in json else httpx.Response(200,json={'choices':[{'message':{'role':'assistant','content':'ok'}}]},request=httpx.Request('POST',url))
    monkeypatch.setattr(agent,'httpx',SimpleNamespace(Client=ModelClient,Timeout=httpx.Timeout,HTTPError=httpx.HTTPError))
    assert client.post('/api/agent/chat',json={'text':'你好','effort':'high'}).status_code==200
    assert payloads[0]['reasoning_effort']=='high' and 'reasoning_effort' not in payloads[1]
    assert not session.get(UserModel,first['id']).send_reasoning
    payloads.clear()
    assert client.post('/api/agent/chat',json={'text':'你好'}).status_code==200
    assert len(payloads)==1 and 'reasoning_effort' not in payloads[0]


def test_range_ordinal_reuses_removed_workspace_names(client,polygon):
    first=client.post('/api/workspace/ranges',json=polygon).json()
    result=client.post('/api/workspace/ranges',json=polygon,params={'used_names':['地形','建筑']})
    assert result.status_code==201 and result.json()['name']=='范围1'
    assert result.json()['id']!=first['id']
