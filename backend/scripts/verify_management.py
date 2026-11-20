"""HTTP integration against isolated Python + Java + PostGIS services."""
import base64
import concurrent.futures
import os
import uuid
import httpx
from sqlalchemy import text
from app.core.database import engine
from app.core.config import get_settings
from app.services.user_models import password

assert get_settings().postgres_db.endswith('_test'), 'Use only the isolated test database'
url=os.environ.get('MANAGEMENT_TEST_URL','http://api-management-test:8000')
client=httpx.Client(base_url=url,timeout=30)
other=httpx.Client(base_url=url,timeout=30)
name='java_'+uuid.uuid4().hex[:16]
secret='synthetic-password-123'

def ok(response,status=200):
    assert response.status_code==status, (response.request.url.path,response.status_code,response.text[:500])
    return response.json()

ok(client.get('/api/external/management-health'))
account=ok(client.get('/api/agent/models'))['account']
uid=account['id']
model=ok(client.put('/api/agent/config',json={'base_url':'https://models.example/v1','model':'integration','api_key':'synthetic-key'}))
ok(client.post('/api/agent/account/register',json={'username':name,'password':secret}),201)
assert ok(client.get('/api/agent/config'))['id']==model['id']
ok(client.post('/api/agent/logout'))
assert client.post('/api/agent/platform/commands',json={'action':'map.reset'}).status_code==401
assert client.post('/api/agent/account/login',json={'username':name,'password':'wrong-password'}).status_code==401
ok(client.post('/api/agent/account/login',json={'username':name,'password':secret}))
assert ok(client.get('/api/agent/config'))['id']==model['id']
# A pre-migration Python password must remain usable by Java.
with engine.begin() as db:db.execute(text('UPDATE user_accounts SET password_hash=:hash WHERE id=:id'),{'hash':password(secret),'id':uid})
ok(client.post('/api/agent/account/login',json={'username':name,'password':secret}))
ok(other.get('/api/agent/models'))
task=ok(client.post('/api/agent/platform/commands',json={'action':'thematic.render','arguments':{'title':'联调'}}),201)
path='/api/agent/platform/commands/'+str(task['id'])
assert other.get(path).status_code==404
assert other.post(path+'/claim').status_code==404
with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
    statuses=list(pool.map(lambda _:client.post(path+'/claim').status_code,range(2)))
assert sorted(statuses)==[200,409],statuses
assert client.post(path+'/complete',json={'status':'completed','result':{'image_data':'invalid'}}).status_code==422
image='data:image/png;base64,'+base64.b64encode(b'\x89PNG\r\n\x1a\nfixture').decode()
finished=ok(client.post(path+'/complete',json={'status':'completed','result':{'title':'联调','image_data':image}}))
assert 'image_data' not in finished['result']
artifact=finished['result']['artifact']['url']
assert client.get(artifact).content==b'\x89PNG\r\n\x1a\nfixture'
assert other.get(artifact).status_code==404
assert client.post(path+'/complete',json={'status':'failed'}).status_code==409
assert ok(client.get('/api/agent/platform/commands'))==[]
assert client.post('/api/agent/platform/commands',json={'action':'unknown'}).status_code==422
ok(client.get('/api/external/resources'))
headers={'Authorization':'Bearer '+get_settings().admin_api_token.get_secret_value()}
resource=ok(client.post('/api/external/resources',headers=headers,json={'name':'联调资源','importer':'测试机构','resource_type':'text','content':'模拟：人员等待救援','longitude':179.5,'latitude':1}),201)
page=ok(client.get('/api/external/resources',params={'limit':1}))
assert page['items'][0]['id']==resource['id']
assert page['next'] is not None
following=ok(client.get('/api/external/resources',params={'limit':1,'before':page['next']}))
assert following['items'][0]['id']!=resource['id']
assert resource['id'] in [r['id'] for r in ok(client.get('/api/external/live',params={'bbox':'170,-5,-170,5'}))['items']]
assert client.get('/api/external/live',params={'bbox':'NaN,0,1,1'}).status_code==422
assert client.get('/api/external/resources',params={'limit':51}).status_code==422
print('PASS: Python/Java login and model compatibility, ownership, concurrent task claim, completion and artifact access, resource ingestion/catalogue pagination, antimeridian filtering, validation')
