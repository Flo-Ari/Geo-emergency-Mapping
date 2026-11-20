"""Real, attributed geographical news. Cursor pagination is backed by stored articles."""
import hashlib,re,html,time,threading
from datetime import datetime,timedelta,timezone
from email.utils import parsedate_to_datetime
from urllib.parse import urlsplit
import xml.etree.ElementTree as ET
import httpx
from sqlalchemy import select,or_,and_
from app.models.spatial import ExternalResource
from app.services.locations import view_place,locate_text
from app.services.external import describe_resource
_cache={};_lock=threading.Lock()
ENGLISH={'武汉市':'Wuhan','北京市':'Beijing','上海市':'Shanghai','广州市':'Guangzhou','深圳市':'Shenzhen','成都市':'Chengdu','重庆市':'Chongqing','杭州市':'Hangzhou','南京市':'Nanjing','天津市':'Tianjin','西安市':'Xian','长沙市':'Changsha','郑州市':'Zhengzhou','济南市':'Jinan','青岛市':'Qingdao','香港特别行政区':'Hong Kong'}

def safe_url(value):
    if not isinstance(value,str):return ''
    p=urlsplit(value)
    return value if p.scheme in {'http','https'} and p.hostname and not p.username and not p.password else ''

def provider(place,before=None):
    """GDELT dates descend; RSS is a source fallback, never synthetic news."""
    query=ENGLISH.get(place['name'],place['name'])
    with httpx.Client(timeout=httpx.Timeout(15,connect=5),follow_redirects=True,headers={'User-Agent':'GeoinfoMapping/1.0 (geographic news reader)'}) as client:
        errors=[]
        try:
            params={'query':f'"{query}" (flood OR fire OR earthquake OR rescue OR geography OR environment OR transport OR weather)','mode':'artlist','format':'json','sort':'datedesc','maxrecords':100,'timespan':'3months'}
            if before:params.pop('timespan');params['enddatetime']=before.strftime('%Y%m%d%H%M%S');params['startdatetime']=(before-timedelta(days=90)).strftime('%Y%m%d%H%M%S')
            response=client.get('https://api.gdeltproject.org/api/v2/doc/doc',params=params);response.raise_for_status()
            items=[]
            for a in response.json().get('articles',[]):
                url=safe_url(a.get('url'))
                if not url:continue
                date=datetime.strptime(a['seendate'],'%Y%m%dT%H%M%SZ').replace(tzinfo=timezone.utc)
                items.append({'title':html.unescape(a.get('title',''))[:200],'content':html.unescape(a.get('title',''))[:240],'url':url,'image':safe_url(a.get('socialimage')),'date':date,'source':a.get('domain','GDELT'),'provider':'GDELT'})
            if items:return items
        except (httpx.HTTPError,ValueError,KeyError) as exc:errors.append(type(exc).__name__)
        # RSS search supports publication-date bounds, so scrolling can request older articles.
        try:
            term=place['name']+' (地理 OR 灾害 OR 气象 OR 交通 OR 环境 OR 救援)'
            if before:term+=' before:'+before.strftime('%Y-%m-%d')
            response=client.get('https://news.google.com/rss/search',params={'q':term,'hl':'zh-CN','gl':'CN','ceid':'CN:zh-Hans'});response.raise_for_status()
            root=ET.fromstring(response.content);items=[]
            for a in root.findall('./channel/item'):
                url=safe_url(a.findtext('link'));title=html.unescape(a.findtext('title') or '')
                if not url:continue
                date=parsedate_to_datetime(a.findtext('pubDate'))
                if before and date>=before:continue
                description=a.findtext('description') or title
                summary=html.unescape(re.sub('<[^>]+>',' ',description));summary=re.sub(r'\s+',' ',summary).strip()
                media=a.find('.//{http://search.yahoo.com/mrss/}content')
                if media is None:media=a.find('.//{http://search.yahoo.com/mrss/}thumbnail')
                image=safe_url(media.get('url')) if media is not None else ''
                if not image:
                    image_match=re.search(r'<img[^>]+src=["\']([^"\']+)',description,re.I)
                    image=safe_url(html.unescape(image_match[1])) if image_match else ''
                location=None
                point=a.findtext('{http://www.georss.org/georss}point')
                if point:
                    try:
                        lat,lon=map(float,point.split())
                        if -90<=lat<=90 and -180<=lon<=180:location={'name':place['name'],'longitude':lon,'latitude':lat,'precision':'新闻源坐标'}
                    except ValueError:pass
                items.append({'location':location,'title':title[:200],'content':summary[:240],'url':url,'image':image,'date':date,'source':a.findtext('source') or '新闻源','provider':'Google News RSS'})
            return items
        except (httpx.HTTPError,ValueError,TypeError,ET.ParseError) as exc:errors.append(type(exc).__name__)
    raise ValueError('新闻源暂不可用，请稍后重试；已有新闻仍可阅读。')

def article_location(article,bounds):
    supplied=article.get('location')
    if supplied and supplied.get('precision')=='新闻源坐标':return supplied
    # The search city is context, not an article location. Never prepend it to the text.
    text=article['title']+' '+article['content']
    for name,alias in ENGLISH.items():
        if re.search(r'(?<!\w)'+re.escape(alias)+r'(?!\w)',text,re.I):text+=' '+name
    try:return locate_text(text,bounds,allow_view_fallback=False)
    except ValueError:return {'name':'位置待核实','longitude':None,'latitude':None,'precision':'新闻未提供坐标或可识别地名，不在地图标注'}

def page(db,bounds,cursor=None):
    place=view_place(bounds);key=place['name'];before=None;before_id=None
    if place['precision'].startswith('当前视图中心'):return {'items':[],'next':None,'place':place,'warning':'当前位置暂未匹配地名，请移动地图或稍后重试。','updated_at':datetime.now(timezone.utc).isoformat()}
    if cursor:
        try:
            stamp,identifier=cursor.rsplit('|',1);before=datetime.fromisoformat(stamp);before_id=int(identifier)
            if before.tzinfo is None or before_id<0:raise ValueError()
        except (ValueError,AttributeError):raise ValueError('新闻游标无效') from None
    def query():
        stmt=select(ExternalResource).where(ExternalResource.origin=='news',ExternalResource.meta['place'].astext==key)
        if before:stmt=stmt.where(or_(ExternalResource.discovered_at<before,and_(ExternalResource.discovered_at==before,ExternalResource.id<before_id)))
        return list(db.scalars(stmt.order_by(ExternalResource.discovered_at.desc(),ExternalResource.id.desc()).limit(11)))
    rows=query();warning='';cachekey=(key,before.isoformat() if before else '')
    with _lock:
        due=time.monotonic()-_cache.get(cachekey,0)>90
    if due and (not before or len(rows)<11):
        try:
            articles=provider(place,before)
            for a in articles:
                checksum='news:'+hashlib.sha256((key+'|'+a['url']).encode()).hexdigest()
                if db.scalar(select(ExternalResource.id).where(ExternalResource.key==checksum)):continue
                location=article_location(a,bounds)
                row=ExternalResource(key=checksum,name=a['title'],importer=a['source'],resource_type='text',origin='news',content=a['content'],category='damage',location=location,meta={'url':a['url'],'image':a['image'],'place':key,'provider':a['provider'],'geolocation_version':3},discovered_at=a['date']);db.add(row);db.flush()
            with _lock:
                if len(_cache)>512:_cache.clear()
                _cache[cachekey]=time.monotonic()
            rows=query()
        except ValueError as exc:warning=str(exc)
    items=rows[:10]
    for row in items:
        if row.meta.get('geolocation_version')!=3:
            row.location=article_location({'location':row.location,'title':row.name,'content':row.content},bounds)
            row.meta={**row.meta,'geolocation_version':3}
    db.flush()
    # A full page may have older upstream articles even when the local cache is exhausted.
    next_cursor=items[-1].discovered_at.isoformat()+'|'+str(items[-1].id) if len(items)==10 else None
    return {'items':[describe_resource(r) for r in items],'next':next_cursor,'place':place,'warning':warning,'updated_at':datetime.now(timezone.utc).isoformat()}
