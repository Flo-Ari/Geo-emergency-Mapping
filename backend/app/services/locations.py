"""Offline Chinese place lookup, with explicit representative-point provenance."""
from functools import lru_cache
import json, math, re
from shapely.geometry import Point
from shapely.strtree import STRtree
from app.services import administrative as admin

@lru_cache(maxsize=1)
def places():
    counties=admin.boundaries();items=list(counties.items());geoms=[value[1] for _,value in items]
    cities={v['code']:v['name'] for v in json.loads((admin.DATA/'admin-cities.json').read_text())}
    return items,STRtree(geoms),cities

def view_place(bounds):
    west,south,east,north=bounds;lng=(west+east)/2;lat=(south+north)/2
    items,index,cities=places();hits=index.query(Point(lng,lat),predicate='intersects')
    if len(hits):
        code,(county,geom)=items[int(hits[0])];name=cities.get(code[:4],county)
        geometry=admin.resolve_codes((code[:4],));from shapely.geometry import shape
        point=shape(geometry).representative_point()
        return {'name':name,'longitude':point.x,'latitude':point.y,'precision':'地名代表点'}
    remote=reverse_place(round(lng,2),round(lat,2))
    if remote:return remote
    return {'name':f'{lat:.2f}°, {lng:.2f}°','longitude':lng,'latitude':lat,'precision':'当前视图中心（待核实）'}

def locate_text(text,bounds,allow_view_fallback=True):
    match=re.search(r'(?:坐标|经纬度)\s*[:：]?\s*(-?\d+(?:\.\d+)?)\s*[,，]\s*(-?\d+(?:\.\d+)?)',text)
    if match:
        lng,lat=map(float,match.groups())
        if -180<=lng<=180 and -90<=lat<=90:return {'name':'文本坐标','longitude':lng,'latitude':lat,'precision':'原文坐标'}
    items,_,cities=places();cx=(bounds[0]+bounds[2])/2;cy=(bounds[1]+bounds[3])/2
    candidates=[]
    for code,(name,geom) in items:
        city=cities.get(code[:4],'')
        if name in text and len(name)>1:
            point=geom.representative_point();candidates.append((0 if city and city.rstrip('市') in text else 1,point.distance(Point(cx,cy)),name,point))
    if candidates:
        _,_,name,p=min(candidates,key=lambda c:(c[0],c[1]));return {'name':name,'longitude':p.x,'latitude':p.y,'precision':'地名代表点'}
    for code,name in cities.items():
        if name in text or len(name.rstrip('市'))>=2 and name.rstrip('市') in text:
            from shapely.geometry import shape
            try:p=shape(admin.resolve_codes((code,))).representative_point()
            except ValueError:continue
            return {'name':name,'longitude':p.x,'latitude':p.y,'precision':'地名代表点'}
    if not allow_view_fallback:raise ValueError('文字资源请提供经纬度或可识别的地名')
    return view_place(bounds)

def classify(text):
    if re.search(r'指令|命令|调度|集结|部署|撤离令|封控',text):return 'command'
    if re.search(r'救援|救助|搜救|急救|安置|救护|支援',text):return 'rescue'
    return 'damage'

def is_report(text):
    if re.search(r'查询|查找|搜索|有哪些|有没有|新闻有哪些|最新新闻|帮我找|请查|[?？]|是否|了吗|么|不要记录|禁止记录|不要发布',text):return False
    return bool(re.match(r'\s*(实况|新闻|灾损|救援|行动指令|现场|快讯)\s*[:：]',text) or re.search(r'发生.{0,12}(水灾|火灾|地震|内涝|坍塌)|已(到达|救出|转移)|请求.{0,10}(救援|支援)',text))


_reverse_lock=__import__('threading').Lock()
_reverse_time=0.
@lru_cache(maxsize=128)
def reverse_place(lng,lat):
    import httpx,time
    global _reverse_time
    with _reverse_lock:
        wait=1-(time.monotonic()-_reverse_time)
        if wait>0:time.sleep(wait)
        _reverse_time=time.monotonic()
        try:
            response=httpx.get('https://nominatim.openstreetmap.org/reverse',params={'lat':lat,'lon':lng,'format':'jsonv2','zoom':10,'accept-language':'en'},headers={'User-Agent':'GeoinfoMapping/1.0 (geographic news reader)'},timeout=5)
            response.raise_for_status();result=response.json();address=result.get('address',{});name=address.get('city') or address.get('town') or address.get('county') or result.get('name')
            if name:return {'name':name,'longitude':float(result['lon']),'latitude':float(result['lat']),'precision':'地名代表点'}
        except (httpx.HTTPError,ValueError,KeyError):pass
    return None
