"""Model configuration and account HTTP endpoints; persistence remains shared."""
from fastapi import APIRouter, HTTPException, Request, Response
from sqlalchemy import select, text
from app.api.routes import DB
from app.models.spatial import UserAccount, UserLogin, UserModel
from app.services import user_models as users
from .schemas import ModelConfig, Account
from . import provider

router = APIRouter(prefix="/api/agent", tags=["模型会话"])
COOKIE = users.COOKIE

def public(config):return users.public(config)

@router.get('/config')
def config(request:Request,response:Response,db:DB):
    return public(users.active(db,users.ensure(db,request,response)))

@router.get('/models')
def models(request:Request,response:Response,db:DB):
    user=users.ensure(db,request,response)
    return {'account':{'id':user.id,'username':user.username},'active_id':user.active_model_id,'items':[public(row) for row in db.scalars(select(UserModel).where(UserModel.user_id==user.id).order_by(UserModel.id))]}

@router.put('/config')
def save(body:ModelConfig,request:Request,response:Response,db:DB):
    user=users.ensure(db,request,response)
    row=users.owned(db,user,body.id) if body.id else None
    key=body.api_key.get_secret_value().strip() if body.api_key else users.decrypt(row.encrypted_key) if row and row.base_url==body.base_url else ''
    if len(key)>4096:raise HTTPException(422,'API Key 过长')
    if not row:row=UserModel(user_id=user.id);db.add(row)
    row.base_url=body.base_url;row.model=body.model;row.protocol=body.protocol;row.provider=body.provider or users.provider(body.base_url,body.model);row.send_reasoning=users.reasoning(body.model,body.protocol);row.encrypted_key=users.encrypt(key)
    db.flush();user.active_model_id=row.id
    return public(row)

@router.post('/models/{id}/activate')
def activate(id:int,request:Request,db:DB):
    user=users.current(db,request)
    if not user:raise HTTPException(401,'请先登录')
    row=users.owned(db,user,id);user.active_model_id=row.id;return public(row)

@router.delete('/models/{id}')
def remove_model(id:int,request:Request,db:DB):
    user=users.current(db,request)
    if not user:raise HTTPException(401,'请先登录')
    row=users.owned(db,user,id);db.delete(row);db.flush()
    if user.active_model_id==id:user.active_model_id=db.scalar(select(UserModel.id).where(UserModel.user_id==user.id).order_by(UserModel.id))
    return public(users.active(db,user))


@router.post('/account/register',status_code=201)
def register(body:Account,request:Request,response:Response,db:DB):
    user=users.ensure(db,request,response)
    if user.username:raise HTTPException(409,'当前已登录注册账号')
    db.execute(text('SELECT pg_advisory_xact_lock(7642082)'))
    if db.scalar(select(UserAccount.id).where(UserAccount.username==body.username)):raise HTTPException(409,'用户名已存在')
    user.username=body.username;user.password_hash=users.password(body.password.get_secret_value())
    return {'id':user.id,'username':user.username}

@router.post('/account/login')
def account_login(body:Account,request:Request,response:Response,db:DB):
    user=db.scalar(select(UserAccount).where(UserAccount.username==body.username))
    if not user or not users.verify(body.password.get_secret_value(),user.password_hash):raise HTTPException(401,'用户名或密码不正确')
    old=request.cookies.get(COOKIE)
    if old:
        login=db.get(UserLogin,users.digest(old))
        if login:db.delete(login)
    users.login(db,user,request,response)
    return {'id':user.id,'username':user.username}

@router.post('/logout')
def logout(request:Request,response:Response,db:DB):
    token=request.cookies.get(COOKIE)
    row=db.get(UserLogin,users.digest(token)) if token else None
    if row:db.delete(row)
    response.delete_cookie(COOKIE,path='/api/agent',httponly=True,samesite='strict')
    return {'ok':True}

@router.post('/test')
def test(request: Request,db:DB):
    c = provider.get_config(request,db)
    payload = {'model':c['model'], 'input':'Reply with OK.', 'store':False, 'max_output_tokens':32} if c['protocol']=='responses' else {'model':c['model'],'messages':[{'role':'user','content':'Reply with OK.'}], 'max_completion_tokens':32}
    if c['send_reasoning']:payload['reasoning' if c['protocol']=='responses' else 'reasoning_effort']={'effort':'low'} if c['protocol']=='responses' else 'low'
    result = provider.call_model(c, payload)
    if 'output' not in result and not result.get('choices'): raise HTTPException(502, '返回数据不符合所选接口协议')
    return {'ok':True}
