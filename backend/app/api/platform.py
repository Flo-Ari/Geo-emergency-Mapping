"""Authenticated commands for capabilities that require the user's live browser."""
import base64,binascii,os
from pathlib import Path
from typing import Literal
from fastapi import APIRouter,Request,HTTPException
from fastapi.responses import FileResponse
from pydantic import Field
from sqlalchemy import select,update
from app.api.routes import DB
from app.schemas.spatial import StrictModel
from app.models.spatial import PlatformTask
from app.services import user_models as users
router=APIRouter(prefix='/api/agent/platform',tags=['CLI 浏览器工具'])
ACTIONS={
 'workspace.inspect':'读取当前视图、图层、可用工具、当前版面与会话状态',
 'map.view':'切换 2d/3d；参数 mode', 'map.basemap':'切换 standard/satellite；参数 basemap',
 'map.fit':'定位范围；参数 bounds [west,south,east,north]', 'map.reset':'重置视图', 'map.zoom':'缩放；参数 direction in/out',
 'map.locate':'请求浏览器定位，需要用户授予浏览器权限',
 'map.draw':'绘制点/线/曲线/手绘/文字/面/指示；参数 kind,geometry,style,text。有 geometry 时直接保存，缺少时启动交互绘制',
 'map.measure':'Turf 即时距离或面积估算；参数 kind,coordinates,unit。precision=postgis 时由服务端作 WGS84 椭球精算；缺少坐标时启动交互测量',
 'map.ruler':'显示三维测量尺；参数 unit,step', 'map.symbol':'绘制行动箭头或疏散箭头；参数 kind,coordinates',
 'layer.update':'修改图层可见性、样式、名称、移除状态；参数 id,visible,style,name,removed',
 'layer.copy-style':'复制图层样式；参数 id', 'layer.paste-style':'粘贴同类要素样式；参数 id',
 'layer.reorder':'重排图层；参数 from,to', 'layer.attributes':'打开属性表；参数 id', 'layer.select':'选择要素；参数 id,ids',
 'layer.labels':'添加/切换关联文字图层；参数 id', 'layer.download':'选择保存文件夹后下载图层；参数 id',
 'file.import':'打开导入弹窗（本地文件由用户选择或页面拖入）',
 'panel.open':'打开工具参数页；参数 view files/filters/results/fetch/events/live/disaster',
 'ui.visibility':'显示/隐藏界面；参数 visible', 'ui.fullscreen':'切换浏览器全屏（部分浏览器需用户点击）',
 'thematic.configure':'编辑版面参数，参数 options',
 'thematic.render':'截取当前地图并制作专题图，参数 options,title；返回成果图及缩略图链接',
 'thematic.template':'按参考图相对位置生成火灾模板并绘图制图；参数 template fire-isolation/fire-positions,bounds,title',
 'session.manage':'会话管理；参数 operation list/create/select/rename/pin/group/group-create/group-rename/effort/delete, id,name,group_id,pinned',
}
class Command(StrictModel):
    action:str
    arguments:dict=Field(default_factory=dict)
class Completion(StrictModel):
    status:Literal['completed','failed']
    result:dict=Field(default_factory=dict)
def owner(db,request):
    user=users.current(db,request)
    if not user:raise HTTPException(401,'请先进入平台或登录用户账号')
    return user
def owned(db,user,id):
    row=db.get(PlatformTask,id)
    if not row or row.user_id!=user.id:raise HTTPException(404,'任务不存在')
    return row
def public(row):return {'id':row.id,'action':row.action,'arguments':row.arguments,'status':row.status,'result':row.result,'created_at':row.created_at.isoformat()}
@router.get('/actions')
def actions():return ACTIONS
@router.post('/commands',status_code=201)
def create(body:Command,request:Request,db:DB):
    user=owner(db,request)
    if body.action not in ACTIONS:raise HTTPException(422,'未知浏览器工具')
    import json
    if len(json.dumps(body.arguments))>2_000_000:raise HTTPException(413,'工具参数过大')
    row=PlatformTask(user_id=user.id,action=body.action,arguments=body.arguments,status='pending',result={});db.add(row);db.flush();return public(row)
@router.get('/commands')
def pending(request:Request,db:DB):
    user=owner(db,request)
    return [public(row) for row in db.scalars(select(PlatformTask).where(PlatformTask.user_id==user.id,PlatformTask.status=='pending').order_by(PlatformTask.id).limit(8))]
@router.get('/commands/{id}')
def get_command(id:int,request:Request,db:DB):return public(owned(db,owner(db,request),id))
@router.post('/commands/{id}/claim')
def claim(id:int,request:Request,db:DB):
    row=owned(db,owner(db,request),id)
    result=db.execute(update(PlatformTask).where(PlatformTask.id==row.id,PlatformTask.status=='pending').values(status='running'))
    if result.rowcount!=1:raise HTTPException(409,'任务已由其他页面领取')
    db.refresh(row);return public(row)
ROOT=Path(os.environ.get('GEOFETCH_ROOT','/var/lib/geoinsight/geofetch'))/'users'
@router.post('/commands/{id}/complete')
def complete(id:int,body:Completion,request:Request,db:DB):
    user=owner(db,request);row=owned(db,user,id)
    if row.status!='running':raise HTTPException(409,'任务未在运行或已完成')
    result=dict(body.result);image=result.pop('image_data',None)
    if image:
        try:
            if len(image)>20_000_000 or not image.startswith('data:image/png;base64,'):raise ValueError()
            raw=base64.b64decode(image.split(',',1)[1],validate=True)
            if not raw.startswith(b'\x89PNG\r\n\x1a\n'):raise ValueError()
        except (ValueError,binascii.Error):raise HTTPException(422,'专题图图像无效') from None
        folder=ROOT/str(user.id)/'thematics';folder.mkdir(parents=True,exist_ok=True);(folder/f'{id}.png').write_bytes(raw)
        result['artifact']={'id':id,'title':str(result.get('title','专题图'))[:200],'url':f'/api/agent/platform/artifacts/{id}','thumbnail':f'/api/agent/platform/artifacts/{id}'}
    row.status=body.status;row.result=result;db.flush();return public(row)
@router.get('/artifacts/{id}')
def artifact(id:int,request:Request,db:DB):
    user=owner(db,request);row=owned(db,user,id);path=ROOT/str(user.id)/'thematics'/f'{id}.png'
    if row.status!='completed' or not path.is_file():raise HTTPException(404,'专题图成果不存在')
    return FileResponse(path,media_type='image/png',filename=f'thematic-{id}.png',content_disposition_type='inline')

@router.post('/run')
def run_command(body:Command,request:Request,db:DB):
    owner(db,request)
    if body.action not in ACTIONS:raise HTTPException(422,'未知浏览器工具')
    from app.services.cli_tools import invoke
    return invoke(request,body.action,body.arguments)
