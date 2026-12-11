from unittest.mock import AsyncMock
import httpx
from fastapi.testclient import TestClient
from app.main import app, settings

OWNER='5aee38f0-17c2-40da-a0dd-5383c5e8cf6a'
SESSION='8b34107d-c4df-4a40-9968-70744d9c7190'
HEADERS={'Authorization':'Bearer test-token'}

def setup(monkeypatch, role='candidate'):
    monkeypatch.setattr(settings,'supabase_url','https://test.supabase.co')
    monkeypatch.setattr(settings,'supabase_publishable_key','public')
    monkeypatch.setattr(settings,'supabase_service_role_key','service')
    monkeypatch.setattr(settings,'gemini_api_key','test')

def test_feedback_saves_validated_report_for_owner(monkeypatch):
    setup(monkeypatch)
    result={'communication':80,'relevance':90,'organization':70,'summary':'Clear answer.', 'strengths':['Specific'], 'improvements':['Add examples'], 'practice_plan':['Explain a project']}
    result['score_explanations']={k:'Evidence from the answer.' for k in ['communication','relevance','organization']}
    result['answer_feedback']=[{'question':n,'grammar':'Clear','completeness':'Add detail','exercise':'Practice an example'} for n in range(1,6)]
    ai=AsyncMock(return_value=result)
    monkeypatch.setattr('app.platform.structured_ai',ai)
    record={'user_id':OWNER,'status':'completed','answers':['answer']*5,'questions':['question']*5,'target_role':'Developer','interview_type':'technical'}
    with TestClient(app) as c:
        app.state.http.get=AsyncMock(return_value=httpx.Response(200,json={'id':OWNER}))
        app.state.http.request=AsyncMock(side_effect=[httpx.Response(200,json=x) for x in [[{'role':'candidate'}],[record],[],[{'ai_enabled':True,'model':'gpt-old'}],[],[{'id':'report-id'}]]])
        r=c.post(f'/api/interviews/{SESSION}/feedback',headers=HEADERS)
        assert r.status_code==200
        assert r.json()['id']=='report-id'
        saved=app.state.http.request.call_args.kwargs['json']
        assert saved['user_id']==OWNER and saved['score']==82
        assert saved['report']['model']==settings.gemini_feedback_model
        assert ai.await_count==1

def test_transcription_rejects_other_owner_before_ai(monkeypatch):
    setup(monkeypatch)
    with TestClient(app) as c:
        app.state.http.get=AsyncMock(return_value=httpx.Response(200,json={'id':OWNER}))
        app.state.http.request=AsyncMock(side_effect=[httpx.Response(200,json=[{'role':'candidate'}]),httpx.Response(200,json=[{'user_id':'someone-else'}])])
        r=c.post(f'/api/interviews/{SESSION}/transcribe/0',headers=HEADERS)
        assert r.status_code==404

def test_feedback_requires_authentication():
    with TestClient(app) as c:
        assert c.post(f'/api/interviews/{SESSION}/feedback').status_code==401

def test_resume_cache_avoids_duplicate_ai_request(monkeypatch):
    import hashlib
    setup(monkeypatch)
    content=b'resume PDF'
    cached={'user_id':OWNER,'source_sha256':hashlib.sha256(content).hexdigest(),'analysis':{'summary':'Cached'}}
    fetch=AsyncMock(return_value=content); ai=AsyncMock()
    monkeypatch.setattr('app.platform.fetch_resume',fetch)
    monkeypatch.setattr('app.platform.analyze_resume_text',ai)
    with TestClient(app) as c:
        app.state.http.get=AsyncMock(return_value=httpx.Response(200,json={'id':OWNER}))
        app.state.http.request=AsyncMock(side_effect=[httpx.Response(200,json=x) for x in [[{'role':'candidate'}],[{'ai_enabled':True,'model':'gemini-2.5-flash'}],[cached]]])
        r=c.post('/api/resume/intelligence',headers=HEADERS)
        assert r.status_code==200 and r.json()['analysis']['summary']=='Cached'
        assert fetch.call_args.args[-1]==OWNER
        ai.assert_not_called()

def test_replaced_resume_does_not_return_stale_analysis(monkeypatch):
    setup(monkeypatch)
    monkeypatch.setattr('app.platform.fetch_resume',AsyncMock(return_value=b'new PDF'))
    with TestClient(app) as c:
        app.state.http.get=AsyncMock(return_value=httpx.Response(200,json={'id':OWNER}))
        app.state.http.request=AsyncMock(side_effect=[httpx.Response(200,json=x) for x in [[{'role':'candidate'}],[{'source_sha256':'0'*64}]]])
        r=c.get('/api/resume/intelligence',headers=HEADERS)
        assert r.status_code==200 and r.json() is None

def test_evaluator_cannot_request_resume_intelligence(monkeypatch):
    setup(monkeypatch)
    fetch=AsyncMock();monkeypatch.setattr('app.platform.fetch_resume',fetch)
    with TestClient(app) as c:
        app.state.http.get=AsyncMock(return_value=httpx.Response(200,json={'id':OWNER}))
        app.state.http.request=AsyncMock(return_value=httpx.Response(200,json=[{'role':'recruiter'}]))
        assert c.post('/api/resume/intelligence',headers=HEADERS).status_code==403
        fetch.assert_not_called()
