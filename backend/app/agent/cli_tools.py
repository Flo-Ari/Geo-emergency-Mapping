"""Bounded process bridge; models select catalogued operations, never shell commands."""
import json,subprocess,sys,os
from app.cli import allowed_agent,catalog
from app.agent.platform import ACTIONS

def tools_catalog():
    from app.main import app
    api={key:{'method':v['method'],'path':v['path'],'description':v['summary']} for key,v in catalog(app.openapi()).items() if allowed_agent(v)}
    return {'api':api,'browser':ACTIONS,'convention':'API arguments: {path:{...},query:{...},body:{...}}; browser actions accept their argument object directly. Browser requires an open logged-in platform tab.'}

def schema(operation):
    from app.main import app
    value=catalog(app.openapi()).get(operation)
    if value and allowed_agent(value):return value
    if operation in ACTIONS:return {'description':ACTIONS[operation]}
    return {'error':'未知或不向智能体开放的操作'}

def invoke(request,operation,arguments):
    envelope={'operation':operation,'arguments':arguments,'cookie':request.headers.get('cookie',''),'authorization':request.headers.get('authorization','')}
    try:
        result=subprocess.run([sys.executable,'-m','app.cli','--server',os.environ.get('GEOEMERGENCY_INTERNAL_URL','http://127.0.0.1:8000'),'agent-execute'],input=json.dumps(envelope),text=True,capture_output=True,timeout=170,check=False)
        output=json.loads(result.stdout)
        if len(result.stdout)>120_000:return {'truncated':True,'result':str(output)[:12000],'message':'结果过大，请使用有范围/数量限制的工具'}
        return output
    except subprocess.TimeoutExpired:return {'error':'工具执行超时；先查询任务状态，不得盲目重复创建任务'}
    except (ValueError,OSError):return {'error':'CLI 工具返回格式异常'}
