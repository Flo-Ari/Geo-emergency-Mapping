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
    provinces={p['code']:p['name'] for p in json.loads((admin.DATA/'admin-provinces.json').read_text())}
    for code in cities:
        if code[:2] in {'11','12','31','50'}:cities[code]=provinces[code[:2]]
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
    labelled=re.search(r'(?:经度|东经)\s*[:：]?\s*(-?\d+(?:\.\d+)?)[°度]?\s*[,，、;；\s]*(?:纬度|北纬)\s*[:：]?\s*(-?\d+(?:\.\d+)?)',text)
    if labelled:
        lng,lat=map(float,labelled.groups())
        if -180<=lng<=180 and -90<=lat<=90:return {'name':'文本坐标','longitude':lng,'latitude':lat,'precision':'原文坐标'}
    items,_,cities=places();cx=(bounds[0]+bounds[2])/2;cy=(bounds[1]+bounds[3])/2
    candidates=[]
    for code,(name,geom) in items:
        city=cities.get(code[:4],'')
        alias=name[:-1] if name.endswith(('区','县','市')) else name
        exact=name in text and len(name)>1
        qualified_alias=len(alias)>=2 and alias in text and city and city.rstrip('市') in text
        if exact or qualified_alias:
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
    return {'name':'当前视图中心','longitude':cx,'latitude':cy,'precision':'未提供可识别地点，暂用当前视图中心（待核实）'}

def classify(text):
    if re.search(r'指令|命令|调度|集结|部署|撤离令|封控',text):return 'command'
    if re.search(r'救援|救助|搜救|急救|安置|救护|支援',text):return 'rescue'
    return 'damage'

def is_news_query(text):
    if not re.search(r'新闻|资讯|报道',text):return False
    if re.match(r'\s*(?:请|帮我)?(?:记录|录入|发布|报告|登记|存入|保存|新增)',text) and not re.search(r'[?？]|能否|是否',text):return False
    if re.match(r'\s*(?:新闻|快讯)\s*[:：]',text) and not re.search(r'给我|帮我|查询|查找|搜索|看看|想看|有哪些|有没有|[?？]',text):return False
    return True

def is_report(text):
    if is_news_query(text):return False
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
