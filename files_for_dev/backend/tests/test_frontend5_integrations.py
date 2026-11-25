import base64
import hashlib
import pytest
from sqlalchemy import select
from app.agent import provider as agent
from app.api import fetch
from app.models.spatial import FetchArtifact, FetchArtifactChunk

@pytest.mark.parametrize('protocol',['chat','responses'])
def test_chat_attachment_payloads(client,monkeypatch,protocol):
    client.put('/api/agent/config',json={'base_url':'https://models.example/v1','model':'fixture','protocol':protocol})
    image='data:image/png;base64,'+base64.b64encode(b'\x89PNG\r\n\x1a\nfixture').decode()
    pdf='data:application/pdf;base64,'+base64.b64encode(b'%PDF-1.7 fixture').decode()
    def model(config,payload):
        content=payload['input' if protocol=='responses' else 'messages'][-1]['content']
        assert '医院,学校' in content[1]['text']
        assert content[2]['type']==('input_image' if protocol=='responses' else 'image_url')
        assert content[3]['type']==('input_file' if protocol=='responses' else 'file')
        return {'output':[{'type':'message','content':[{'type':'output_text','text':'附件已读取'}]}]} if protocol=='responses' else {'choices':[{'message':{'role':'assistant','content':'附件已读取'}}]}
    monkeypatch.setattr(agent,'call_model',model)
    result=client.post('/api/agent/chat',json={'text':'检查附件','attachments':[{'name':'x.csv','kind':'text','content':'医院,学校'},{'name':'x.png','kind':'image','content':image},{'name':'x.pdf','kind':'pdf','content':pdf}]})
    assert result.status_code==200 and result.json()['text']=='附件已读取'
    client.post('/api/agent/logout')


def test_attachment_limits_and_signature(client):
    body={'text':'检查','attachments':[{'name':'x.png','kind':'image','content':'data:image/png;base64,'+base64.b64encode(b'not an image').decode()}]}
    assert client.post('/api/agent/chat',json=body).status_code==422
    body['attachments']=[{'name':'x.txt','kind':'text','content':'a'*24001}]
    assert client.post('/api/agent/chat',json=body).status_code==422
    body['attachments']=[{'name':'x.txt','kind':'text','content':'a'}]*5
    assert client.post('/api/agent/chat',json=body).status_code==422


def test_archive_requires_local_save_and_preserves_binary_chunks(client,session,tmp_path,monkeypatch):
    data=b'\x00raster\xff'*(160000)
    (tmp_path/'test.tif').write_bytes(data)
    job={'id':'archive-fixture','status':'completed','output':str(tmp_path),'files':['test.tif']}
    monkeypatch.setitem(fetch.manager.jobs,job['id'],job)
    monkeypatch.setattr(fetch.manager,'save',lambda job:None)
    called=[]
    monkeypatch.setattr(fetch,'run_archive',lambda key:called.append(key))
    assert client.post('/api/fetch/jobs/archive-fixture/archive',json={'local_saved':False}).status_code==422
    assert called==[]
    assert client.post('/api/fetch/jobs/archive-fixture/archive',json={'local_saved':True}).status_code==202
    assert called==['archive-fixture']
    assert client.post('/api/fetch/jobs/archive-fixture/archive',json={'local_saved':True}).status_code==202
    assert called==['archive-fixture']
    fetch.archive_products('archive-fixture',session)
    artifact=session.scalar(select(FetchArtifact).where(FetchArtifact.job_id=='archive-fixture'))
    blocks=session.scalars(select(FetchArtifactChunk.content).where(FetchArtifactChunk.artifact_id==artifact.id).order_by(FetchArtifactChunk.sequence)).all()
    assert len(blocks)>1 and b''.join(blocks)==data
    assert artifact.sha256==hashlib.sha256(data).hexdigest()
    fetch.archive_products('archive-fixture',session)
    assert len(session.scalars(select(FetchArtifact).where(FetchArtifact.job_id=='archive-fixture')).all())==1


def test_archive_rejects_unfinished_job_and_file_escape(client,session,tmp_path,monkeypatch):
    job={'id':'bad-archive','status':'running','output':str(tmp_path),'files':['../private']}
    monkeypatch.setitem(fetch.manager.jobs,job['id'],job)
    assert client.post('/api/fetch/jobs/bad-archive/archive',json={'local_saved':True}).status_code==409
    job['status']='completed'
    with pytest.raises(ValueError):fetch.archive_products('bad-archive',session)
