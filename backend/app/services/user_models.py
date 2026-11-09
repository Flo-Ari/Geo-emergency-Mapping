"""Persistent per-user settings. Keys are encrypted with a stable volume-owned key."""
import hashlib,hmac,secrets,os
from pathlib import Path
from cryptography.fernet import Fernet,InvalidToken
from fastapi import HTTPException
from sqlalchemy import select
from app.models.spatial import UserAccount,UserLogin,UserModel
COOKIE='geoinsight_session'
DEVICE='geoemercency_device'
KEY_FILE=Path(os.environ.get('GEOFETCH_ROOT','/var/lib/geoinsight/geofetch'))/'users'/'model-key.bin'

def digest(value):return hashlib.sha256(value.encode()).hexdigest()
def cipher():
    KEY_FILE.parent.mkdir(parents=True,exist_ok=True)
    if not KEY_FILE.exists():
        temporary=KEY_FILE.with_name('.model-key-'+secrets.token_hex(8))
        fd=os.open(temporary,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        try:
            with os.fdopen(fd,'wb') as file:file.write(Fernet.generate_key());file.flush();os.fsync(file.fileno())
            try:os.link(temporary,KEY_FILE)
            except FileExistsError:pass
        finally:temporary.unlink(missing_ok=True)
    return Fernet(KEY_FILE.read_bytes())
def encrypt(value):return cipher().encrypt(value.encode()).decode()
def decrypt(value):
    try:return cipher().decrypt(value.encode()).decode()
    except InvalidToken:raise HTTPException(503,'模型密钥无法读取，请检查用户数据卷中的加密密钥') from None
def password(value,salt=None):
    salt=salt or secrets.token_hex(16)
    return salt+':'+hashlib.pbkdf2_hmac('sha256',value.encode(),salt.encode(),600000).hex()
def verify(value,hashed):return bool(hashed and hmac.compare_digest(password(value,hashed.split(':')[0]),hashed))
def cookie(response,request,name,value):response.set_cookie(name,value,max_age=10*365*86400,httponly=True,samesite='strict',secure=request.url.scheme=='https',path='/api/agent')
def login(db,user,request,response):
    token=secrets.token_urlsafe(32);db.add(UserLogin(token_hash=digest(token),user_id=user.id));db.flush();cookie(response,request,COOKIE,token);return user
def current(db,request):
    token=request.cookies.get(COOKIE,'');row=db.get(UserLogin,digest(token)) if token else None
    return db.get(UserAccount,row.user_id) if row else None
def ensure(db,request,response):
    user=current(db,request)
    if user:return user
    device=request.cookies.get(DEVICE,'');user=db.scalar(select(UserAccount).where(UserAccount.device_hash==digest(device),UserAccount.username.is_(None))) if device else None
    if not user:
        device=secrets.token_urlsafe(32);user=UserAccount(device_hash=digest(device));db.add(user);db.flush();cookie(response,request,DEVICE,device)
    return login(db,user,request,response)
def owned(db,user,id):
    row=db.get(UserModel,id)
    if not row or row.user_id!=user.id:raise HTTPException(404,'模型配置不存在')
    return row
def public(row):
    if not row:return {'configured':False,'base_url':'','model':'','provider':'generic','protocol':'chat','send_reasoning':False,'id':None}
    return {'configured':True,'id':row.id,'base_url':row.base_url,'model':row.model,'provider':row.provider,'protocol':row.protocol,'send_reasoning':row.send_reasoning}
def active(db,user):return owned(db,user,user.active_model_id) if user and user.active_model_id else None
def runtime(db,request):
    user=current(db,request);row=active(db,user)
    if not row:raise HTTPException(409,'请先配置模型 API')
    return {**public(row),'key':decrypt(row.encrypted_key)}
def provider(url,model):
    text=(url+' '+model).lower()
    for name,terms in [('deepseek',['deepseek']),('anthropic',['anthropic','claude']),('gemini',['gemini','generativelanguage']),('qwen',['qwen','dashscope','aliyuncs']),('moonshot',['moonshot','kimi']),('zhipu',['zhipu','bigmodel','glm-']),('openai',['openai','gpt-','o1','o3','o4']),('ollama',['ollama',':11434'])]:
        if any(term in text for term in terms):return name
    return 'generic'
def reasoning(model,protocol):
    # Negotiate with the provider on test/first use instead of guessing from a model name.
    return True
