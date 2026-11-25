"""Model transport and per-user runtime configuration."""
import re
import httpx
from fastapi import HTTPException
from app.models.spatial import UserModel
from app.services import user_models as users

def call_model(config, payload):
    headers = {'Authorization': 'Bearer '+config['key']} if config['key'] else {}
    path = '/responses' if config['protocol'] == 'responses' else '/chat/completions'
    try:
        with httpx.Client(timeout=httpx.Timeout(25, connect=8), follow_redirects=False, trust_env=False) as client:
            response = client.post(config['base_url']+path, headers=headers, json=payload)
            if response.status_code in {400,422} and ('reasoning' in payload or 'reasoning_effort' in payload) and re.search(r'reasoning|unsupported.parameter|unknown.parameter',response.text,re.I):
                retry={k:v for k,v in payload.items() if k not in {'reasoning','reasoning_effort'}}
                response=client.post(config['base_url']+path,headers=headers,json=retry)
                if response.status_code<300:
                    config['send_reasoning']=False
                    if config.get('_reasoning_rejected'):config['_reasoning_rejected']()
        if response.status_code >= 300:
            raise HTTPException(502, f'模型服务返回 HTTP {response.status_code}，请检查地址、密钥、模型与接口协议')
        return response.json()
    except (httpx.HTTPError, ValueError):
        raise HTTPException(502, '模型服务连接失败、超时或返回格式无效') from None

def get_config(request,db):
    value=users.runtime(db,request)
    def rejected():
        row=db.get(UserModel,value['id']);row.send_reasoning=False
    value['_reasoning_rejected']=rejected
    return value
