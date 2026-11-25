from datetime import datetime,timezone
from sqlalchemy import select,func
from app.models.spatial import ExternalResource
from app.services import locations,news

BOUNDS=[114.2,30.5,114.4,30.7]

def test_news_questions_never_create_live_reports(client,session):
    before=session.scalar(select(func.count()).select_from(ExternalResource))
    for question in ['给我武汉发生火灾的新闻','看看救援相关新闻','新闻：帮我找北京火灾的报道','武汉发生火灾有什么新闻']:
        assert locations.is_news_query(question)
        response=client.post('/api/external/interpret',json={'content':question,'bbox':','.join(map(str,BOUNDS))})
        assert response.status_code==200 and response.json()=={'record':None,'intent':'news'}
    assert session.scalar(select(func.count()).select_from(ExternalResource))==before
    assert locations.is_report('实况：武汉市发生火灾')
    assert locations.is_report('新闻：武汉市发生火灾')

def test_news_location_uses_article_not_search_city_and_never_fakes_a_view_location():
    result=news.article_location({'title':'北京市发布气象预警','content':'北京迎来降温'},BOUNDS)
    assert result['name']=='北京市' and 115<result['longitude']<118 and 39<result['latitude']<42
    english=news.article_location({'title':'Fire safety in Beijing','content':'Latest report'},BOUNDS)
    assert english['name']=='北京市'
    district=news.article_location({'title':'武汉汉阳医院周边交通调整','content':'武汉市交通信息'},BOUNDS)
    assert district['name']=='汉阳区'
    missing=news.article_location({'title':'防灾安全知识','content':'加强风险防范'},BOUNDS)
    assert missing['longitude'] is None and missing['latitude'] is None
    exact=news.article_location({'title':'现场报道','content':'东经114.32，北纬30.61'},BOUNDS)
    assert exact['longitude']==114.32 and exact['latitude']==30.61
    source={'name':'源坐标','longitude':116.3,'latitude':39.9,'precision':'新闻源坐标'}
    assert news.article_location({'title':'武汉市新闻','content':'摘要','location':source},BOUNDS)==source
    live=locations.locate_text('未填写地点的现场情况',BOUNDS)
    assert live['longitude']==(BOUNDS[0]+BOUNDS[2])/2 and '视图中心' in live['precision']

def test_agent_news_request_returns_news_even_if_model_tries_to_record_it(client,session,monkeypatch):
    from app.agent import provider as agent
    client.put('/api/agent/config',json={'base_url':'https://models.example/v1','model':'fixture','protocol':'chat'})
    monkeypatch.setattr(news,'page',lambda *_:{'items':[],'next':None,'place':{'name':'武汉市','longitude':114.3,'latitude':30.6,'precision':'地名代表点'},'warning':'','updated_at':datetime.now(timezone.utc).isoformat()})
    answers=iter([{'choices':[{'message':{'role':'assistant','content':None,'tool_calls':[{'id':'r','function':{'name':'record_situation','arguments':'{"category":"rescue"}'}}]}}]},{'choices':[{'message':{'role':'assistant','content':'以下为新闻。'}}]}])
    monkeypatch.setattr(agent,'call_model',lambda *_:next(answers))
    before=session.scalar(select(func.count()).select_from(ExternalResource))
    reply=client.post('/api/agent/chat',json={'text':'给我武汉发生火灾的新闻','bbox':','.join(map(str,BOUNDS))})
    assert reply.status_code==200,reply.text
    assert reply.json()['resource'] is None and reply.json()['news']['place']['name']=='武汉市'
    assert session.scalar(select(func.count()).select_from(ExternalResource))==before
