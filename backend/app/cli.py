"""JSON CLI for every HTTP endpoint and authenticated live-browser action.
No shell evaluation. Secrets enter through environment or private stdin, never argv.
"""
import argparse,json,os,sys,time
from pathlib import Path
from contextlib import ExitStack
from urllib.parse import quote
import httpx

def catalog(spec):
    return {operation['operationId']:{'method':method.upper(),'path':path,'summary':operation.get('summary',''),'parameters':operation.get('parameters',[]),'requestBody':operation.get('requestBody'), 'components':spec.get('components',{})} for path,methods in spec['paths'].items() for method,operation in methods.items() if method in {'get','post','put','patch','delete'} and 'operationId' in operation}

def allowed_agent(operation):
    if operation['path'].startswith('/api/external/') and operation['method']!='GET':return False
    if operation['method']=='GET' and operation['path']=='/api/agent/platform/commands/{id}':return True
    return not any(x in operation['path'] for x in ['/account/','/logout','/config','/models','/agent/chat','/agent/test','/platform/commands','/platform/artifacts','/platform/run','/admin/','/workspace/imports','/workspace/drawings','/workspace/ranges','/workspace/labels','/external/upload','/external/resources']) or operation['method']=='GET' and operation['path'] in {'/api/external/resources','/api/agent/platform/actions'}

def api_call(client,operation,args,output=None,allow_files=True):
    path=operation['path']
    for key,value in args.get('path',{}).items():path=path.replace('{'+key+'}',quote(str(value),safe=''))
    if '{' in path:raise ValueError('缺少 path 路径参数')
    files=args.get('files',{})
    if files and not allow_files:raise ValueError('智能体不能读取任意服务器文件，请使用已导入资源')
    with ExitStack() as stack:
        uploads={name:(Path(file).name,stack.enter_context(open(file,'rb'))) for name,file in files.items()}
        kwargs={'params':args.get('query',{})}
        if uploads:kwargs.update(files=uploads,data=args.get('body',{}))
        elif 'body' in args:kwargs['json']=args['body']
        with client.stream(operation['method'],path,**kwargs) as response:
            if response.status_code>=400:
                response.read();raise ValueError(f'HTTP {response.status_code}: '+response.text[:1000])
            if output:
                target=Path(output);target.parent.mkdir(parents=True,exist_ok=True)
                with target.open('wb') as file:
                    for chunk in response.iter_bytes():file.write(chunk)
                return {'saved':str(target),'content_type':response.headers.get('content-type')}
            response.read()
            if 'json' in response.headers.get('content-type',''):return response.json()
            return {'content_type':response.headers.get('content-type'),'bytes':len(response.content),'message':'二进制成果使用 --output 保存，或通过平台下载工具选择位置'}

def execute(client,operation,args,wait=150,output=None,agent=False):
    actions=client.get('/api/agent/platform/actions');actions.raise_for_status();actions=actions.json()
    if operation in actions:
        if agent and (operation in {'layer.paste-style','layer.labels'} or operation=='layer.update' and 'style' in args) and int(args.get('id',0))>-1000000000:
            raise ValueError('智能体制图必须新建临时图层，不能修改或派生现有持久图层样式；请用 map.draw 重新绘制')
        response=client.post('/api/agent/platform/commands',json={'action':operation,'arguments':args});response.raise_for_status();task=response.json()
        deadline=time.monotonic()+wait
        while task['status'] in {'pending','running'} and time.monotonic()<deadline:
            time.sleep(.35);response=client.get('/api/agent/platform/commands/'+str(task['id']));response.raise_for_status();task=response.json()
        if task['status']=='failed':raise ValueError(task['result'].get('error','浏览器工具失败'))
        return task['result'] if task['status']=='completed' else {**task,'message':'尚未完成；请保持已登录的平台页面打开，使用命令 ID 查询状态，不能报告执行成功'}
    response=client.get('/openapi.json');response.raise_for_status();operations=catalog(response.json())
    if operation not in operations:raise ValueError('未知操作；先运行 geoemergency catalog 或 schema')
    entry=operations[operation]
    if agent and not allowed_agent(entry):raise ValueError('此认证、凭据、管理或递归操作不向智能体开放；请由用户在配置页面操作')
    return api_call(client,entry,args,output,allow_files=not agent)

def main():
    parser=argparse.ArgumentParser(description='Geo-emergency Mapping: all API operations and live browser tools, JSON in/out')
    parser.add_argument('--server',default=os.environ.get('GEOEMERGENCY_SERVER','http://127.0.0.1:8000'))
    parser.add_argument('--session-file',default=os.environ.get('GEOEMERGENCY_SESSION_FILE',str(Path.home()/'.config/geoemergency/session.json')))
    sub=parser.add_subparsers(dest='command',required=True)
    sub.add_parser('catalog');schema=sub.add_parser('schema');schema.add_argument('operation')
    call=sub.add_parser('call');call.add_argument('operation');call.add_argument('--json',default='{}',help='JSON 对象、@文件，或 - 从 stdin 读取');call.add_argument('--output');call.add_argument('--wait',type=float,default=150)
    # Private process protocol used by the agent. Credentials are only in stdin.
    sub.add_parser('agent-execute')
    args=parser.parse_args();private=args.command=='agent-execute';session=Path(args.session_file)
    try:
        envelope=json.load(sys.stdin) if private else {}
        headers={}
        cookie=envelope.get('cookie') if private else os.environ.get('GEOEMERGENCY_COOKIE','')
        if not private and not cookie and session.is_file():cookie=json.loads(session.read_text()).get('cookie','')
        if cookie:headers['Cookie']=cookie
        bearer=envelope.get('authorization') if private else os.environ.get('GEOEMERGENCY_TOKEN','')
        if bearer:headers['Authorization']=bearer if bearer.startswith('Bearer ') else 'Bearer '+bearer
        with httpx.Client(base_url=args.server.rstrip('/'),headers=headers,timeout=180,follow_redirects=False,trust_env=False) as client:
            if args.command=='catalog':
                spec=client.get('/openapi.json');spec.raise_for_status();result={'api':{k:{'method':v['method'],'path':v['path'],'summary':v['summary']} for k,v in catalog(spec.json()).items()},'browser':client.get('/api/agent/platform/actions').json()}
            elif args.command=='schema':
                spec=client.get('/openapi.json');spec.raise_for_status();result=catalog(spec.json()).get(args.operation)
                if result is None:result={'action':args.operation,'description':client.get('/api/agent/platform/actions').json().get(args.operation),'arguments':'JSON object; consult action description'}
            else:
                if private:operation=envelope['operation'];body=envelope.get('arguments',{})
                else:
                    operation=args.operation;raw=args.json;body=json.load(sys.stdin) if raw=='-' else json.loads(Path(raw[1:]).read_text() if raw.startswith('@') else raw)
                if not isinstance(body,dict):raise ValueError('参数必须为 JSON 对象')
                result=execute(client,operation,body,wait=150 if private else min(600,max(0,args.wait)),output=None if private else args.output,agent=private)
            if not private and client.cookies:
                existing=cookie.split('; ') if cookie else []
                cookies={item.split('=',1)[0]:item.split('=',1)[1] for item in existing if '=' in item}
                cookies.update({c.name:c.value for c in client.cookies.jar});session.parent.mkdir(parents=True,exist_ok=True)
                fd=os.open(session,os.O_WRONLY|os.O_CREAT|os.O_TRUNC,0o600)
                with os.fdopen(fd,'w') as file:json.dump({'cookie':'; '.join(k+'='+v for k,v in cookies.items())},file)
                os.chmod(session,0o600)
            print(json.dumps(result,ensure_ascii=False,default=str))
    except Exception as exc:
        # Never include process input or credentials in diagnostics.
        print(json.dumps({'error':str(exc)[:1500]},ensure_ascii=False));return 1
    return 0
if __name__=='__main__':raise SystemExit(main())
