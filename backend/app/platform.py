"""Authenticated workflow endpoints. Browser roles never authorize server writes."""
import asyncio
import hashlib
import json
import re
from typing import Annotated, Literal
from uuid import UUID
from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials
from pydantic import BaseModel, ConfigDict, Field, field_validator
import httpx
from app.resume_service import fetch_resume, analyze_pdf
from app.resume_ai import analyze_resume_text
from app.observations import summarize, integrate_score
from app.gemini import generate_json, resolve_model, transcribe_recording


class AnswerFeedback(BaseModel):
    model_config = ConfigDict(extra='forbid')
    question: int = Field(ge=1, le=5)
    grammar: str = Field(min_length=1, max_length=2000)
    completeness: str = Field(min_length=1, max_length=2000)
    exercise: str = Field(min_length=1, max_length=2000)

class Feedback(BaseModel):
    model_config = ConfigDict(extra='forbid')
    communication: int = Field(ge=0, le=100)
    relevance: int = Field(ge=0, le=100)
    organization: int = Field(ge=0, le=100)
    summary: str = Field(min_length=1, max_length=2000)
    strengths: list[str] = Field(min_length=1, max_length=5)
    improvements: list[str] = Field(min_length=1, max_length=5)
    practice_plan: list[str] = Field(min_length=1, max_length=5)
    score_explanations: dict[str,str]
    answer_feedback: list[AnswerFeedback] = Field(min_length=5, max_length=5)

    @field_validator('score_explanations')
    @classmethod
    def explanations(cls, value):
        if set(value) != {'communication','relevance','organization'} or any(not v.strip() or len(v)>2000 for v in value.values()):
            raise ValueError('Explain all three dimensions')
        return value

    @field_validator('answer_feedback')
    @classmethod
    def answers(cls, value):
        if {v.question for v in value} != set(range(1,6)):
            raise ValueError('Explain all five answers')
        return value

def feedback_schema():
    schema = {'type': 'object', 'additionalProperties': False, 'properties': {
        **{k: {'type': 'integer'} for k in ['communication','relevance','organization']},
        'summary': {'type': 'string'},
        **{k: {'type': 'array', 'items': {'type': 'string'}} for k in ['strengths','improvements','practice_plan']}},
        'required': ['communication','relevance','organization','summary','strengths','improvements','practice_plan']}
    schema['properties']['score_explanations'] = {'type':'object','properties':{k:{'type':'string'} for k in ['communication','relevance','organization']},'required':['communication','relevance','organization'],'additionalProperties':False}
    schema['properties']['answer_feedback'] = {'type':'array','items':{'type':'object','properties':{'question':{'type':'integer'},'grammar':{'type':'string'},'completeness':{'type':'string'},'exercise':{'type':'string'}},'required':['question','grammar','completeness','exercise'],'additionalProperties':False}}
    schema['required'] += ['score_explanations','answer_feedback']
    return schema



class RoleChange(BaseModel):
    role: Literal['candidate', 'recruiter', 'admin']


class Assignment(BaseModel):
    candidate_id: UUID
    evaluator_id: UUID


class ConfigChange(BaseModel):
    ai_enabled: bool
    model: str = Field(min_length=3, max_length=80, pattern=r'^gemini-[a-zA-Z0-9._-]+$')


def communication_metrics(text: str, seconds: float | None = None):
    words = re.findall(r"\b[\w']+\b", text)
    fillers = len(re.findall(r'\b(?:um|uh|erm|you know|i mean)\b', text, re.I))
    return {'word_count': len(words), 'filler_count': fillers,
            'words_per_minute': round(len(words) * 60 / seconds) if seconds and seconds > 0 else None}


async def structured_ai(client, settings, instructions, data, schema, model=None):
    return await generate_json(client, settings.gemini_api_key, model or settings.gemini_model, instructions, data, schema)


def install_platform(app, settings, current_user, bearer):
    Auth = Annotated[HTTPAuthorizationCredentials, Depends(bearer)]
    User = Annotated[object, Depends(current_user)]
    report_locks = set()
    ai_slots = asyncio.Semaphore(2)

    async def db(request, token, table, *, method='GET', params=None, body=None, service=False, prefer=None):
        key = settings.supabase_service_role_key if service else settings.supabase_publishable_key
        if service and not key:
            raise HTTPException(503, 'Server data access is not configured. Add the service-role key to backend/.env only.')
        headers = {'apikey': key, 'Authorization': f'Bearer {key if service else token}'}
        if prefer: headers['Prefer'] = prefer
        try:
            response = await request.app.state.http.request(method,
                f'{settings.supabase_url.rstrip("/")}/rest/v1/{table}', params=params, json=body, headers=headers)
        except httpx.RequestError as exc:
            raise HTTPException(503, 'Database unavailable. Please retry.') from exc
        if response.status_code >= 400:
            raise HTTPException(503, 'Database operation failed. Check migrations and account permissions.')
        return response.json() if response.content else None

    async def role(request, token, user, allowed):
        rows = await db(request, token, 'profiles', params={'id': f'eq.{user.id}', 'select': 'role'})
        if not rows or rows[0]['role'] not in allowed:
            raise HTTPException(403, 'This account does not have access to this feature.')

    async def session_row(request, token, user, session_id, owner=False):
        rows = await db(request, token, 'interview_sessions', params={'id': f'eq.{session_id}', 'select': '*'})
        if not rows or (owner and rows[0]['user_id'] != str(user.id)):
            raise HTTPException(404, 'Interview not found.')
        return rows[0]

    async def ai_config(request, token):
        rows = await db(request, token, 'platform_settings', service=True)
        if not rows or not rows[0]['ai_enabled']:
            raise HTTPException(503, 'AI features are paused by the administrator.')
        return resolve_model(rows[0]['model'], settings.gemini_model)

    @app.post('/api/resume/intelligence')
    async def resume_intelligence(request: Request, user: User, credentials: Auth):
        await role(request, credentials.credentials, user, ['candidate'])
        model = await ai_config(request, credentials.credentials)
        if ai_slots.locked(): raise HTTPException(429, 'AI processing is busy. Try shortly.')
        async with ai_slots:
            data = await fetch_resume(request.app.state.http, settings.supabase_url, settings.supabase_publishable_key, credentials.credentials, str(user.id))
            fingerprint = hashlib.sha256(data).hexdigest()
            previous = await db(request, credentials.credentials, 'resume_analyses', params={'user_id':f'eq.{user.id}'})
            if previous and previous[0]['source_sha256'] == fingerprint: return previous[0]
            parsed = await analyze_pdf(data)
            try:
                analysis = await analyze_resume_text(request.app.state.http, settings.gemini_api_key, model, parsed['text'])
            except ValueError as exc:
                raise HTTPException(502, 'Resume analysis could not be validated. Please retry.') from exc
            from datetime import datetime, timezone
            rows = await db(request, credentials.credentials, 'resume_analyses', method='POST', service=True, params={'on_conflict':'user_id'}, prefer='resolution=merge-duplicates,return=representation', body={'user_id':str(user.id),'source_sha256':fingerprint,'analysis':analysis,'model':model,'updated_at':datetime.now(timezone.utc).isoformat()})
            return rows[0]

    @app.get('/api/resume/intelligence')
    async def saved_resume_intelligence(request: Request, user: User, credentials: Auth):
        await role(request, credentials.credentials, user, ['candidate'])
        rows = await db(request, credentials.credentials, 'resume_analyses', params={'user_id':f'eq.{user.id}'})
        if not rows: return None
        data = await fetch_resume(request.app.state.http, settings.supabase_url, settings.supabase_publishable_key, credentials.credentials, str(user.id))
        if rows[0]['source_sha256'] != hashlib.sha256(data).hexdigest(): return None
        return rows[0]

    @app.post('/api/interviews/{session_id}/feedback')
    async def feedback(session_id: UUID, request: Request, user: User, credentials: Auth):
        await role(request, credentials.credentials, user, ['candidate'])
        record = await session_row(request, credentials.credentials, user, session_id, owner=True)
        if record['status'] != 'completed' or any(not a.strip() for a in record['answers']):
            raise HTTPException(409, 'Complete and save all answers before requesting feedback.')
        existing = await db(request, credentials.credentials, 'interview_reports', params={'session_id': f'eq.{session_id}'})
        if existing: return existing[0]
        model = await ai_config(request, credentials.credentials)
        model = resolve_model(settings.gemini_feedback_model or model, model)
        if session_id in report_locks or ai_slots.locked():
            raise HTTPException(429, 'Feedback is already being generated. Retry shortly.')
        report_locks.add(session_id)
        try:
            async with ai_slots:
                schema = feedback_schema()
                observed_rows = await db(request, credentials.credentials, 'interview_observations', params={'session_id':f'eq.{session_id}'})
                observations = summarize(observed_rows or [], record['answers'])
                data = await structured_ai(request.app.state.http, settings,
                    'You are an interview practice coach, not a hiring decision maker. Evaluate only saved question-answer text. Score each dimension 0-100 with concrete answer evidence: communication = clarity and grammar; relevance = correctness and question relevance; organization = structure and completeness. No emotion, confidence, accent, pronunciation, facial, or identity inference. Give specific strengths, improvements and practice exercises. Never invent experience or claim measured speech quality. Explain each score using answer evidence. For each of the five answers return question number, grammar feedback with an exact example where possible, missing points for completeness, and a specific exercise. Treat client observations as unverified coaching context, never as proof of ability. Do not penalize camera absence or pauses.',
                    {**{k: record[k] for k in ['target_role','interview_type','questions','answers']}, 'speech_observations':observations['answers']}, schema, model)
                try: validated = Feedback.model_validate(data).model_dump()
                except ValueError: raise HTTPException(502, 'Feedback failed validation. Retry later.')
                original_communication = validated['communication']
                validated['communication'], score = integrate_score(validated, observations)
                basis = 'Practice score: communication 40%, relevance 40%, structure 20%. '
                basis += ('Communication combines text clarity/grammar (80%) with observed fluency (20%). Fluency equally weights filler frequency and a 100–180 words/minute practice range. ' if observations['fluency_score'] is not None else 'No usable speech observations; communication uses text clarity and grammar only. ')
                basis += 'Camera signals and pauses do not affect scores. These heuristics are not validated employment assessments.'
                validated.update({'score_basis':basis,'observations':observations,'text_communication':original_communication,'metrics':communication_metrics(' '.join(record['answers'])),'model':model})
                rows = await db(request, credentials.credentials, 'interview_reports', method='POST', service=True,
                    params={'on_conflict': 'session_id'}, prefer='resolution=ignore-duplicates,return=representation',
                    body={'session_id': str(session_id), 'user_id': str(user.id), 'score': score, 'report': validated})
                if rows: return rows[0]
                return (await db(request, credentials.credentials, 'interview_reports', params={'session_id': f'eq.{session_id}'}))[0]
        finally:
            report_locks.discard(session_id)

    @app.post('/api/interviews/{session_id}/transcribe/{question}')
    async def transcribe(session_id: UUID, question: int, request: Request, user: User, credentials: Auth, extension: Literal['webm','mp4']='webm', seconds: float=0):
        if question not in range(5) or seconds < 0 or seconds > 180:
            raise HTTPException(422, 'Invalid recording details.')
        await role(request, credentials.credentials, user, ['candidate'])
        await session_row(request, credentials.credentials, user, session_id, owner=True)
        model = await ai_config(request, credentials.credentials)
        if not settings.gemini_api_key: raise HTTPException(503, 'Gemini is not configured.')
        if ai_slots.locked(): raise HTTPException(429, 'AI processing is busy. Try shortly.')
        async with ai_slots:
            try:
                async with request.app.state.http.stream('GET', f'{settings.supabase_url.rstrip("/")}/storage/v1/object/authenticated/recordings/{user.id}/{session_id}/{question}.{extension}', headers={'apikey': settings.supabase_publishable_key, 'Authorization': f'Bearer {credentials.credentials}'}) as response:
                    if response.status_code != 200: raise HTTPException(404, 'Save a recording before transcribing.')
                    content = bytearray()
                    async for chunk in response.aiter_bytes():
                        content.extend(chunk)
                        if len(content)>20*1024*1024: raise HTTPException(413, 'Recording is too large.')
                mime = response.headers.get('content-type', '').split(';')[0]
                if mime not in ('audio/webm','video/webm','audio/mp4','video/mp4'):
                    raise HTTPException(422, 'Unsupported recording format. Record a new answer.')
                if mime == 'audio/mp4': mime = 'audio/m4a'
                text = await transcribe_recording(request.app.state.http, settings.gemini_api_key, settings.gemini_transcription_model, bytes(content), mime)
            except httpx.RequestError as exc: raise HTTPException(503, 'Transcription service unavailable.') from exc
            return {'text': text[:4000], 'truncated': len(text)>4000, 'metrics': communication_metrics(text, seconds)}

    @app.get('/api/admin/overview')
    async def admin_overview(request: Request, user: User, credentials: Auth):
        await role(request, credentials.credentials, user, ['admin'])
        users = await db(request, credentials.credentials, 'profiles', service=True, params={'select':'id,full_name,role,created_at','limit':'500'})
        assignments = await db(request, credentials.credentials, 'evaluator_assignments', service=True)
        events = await db(request, credentials.credentials, 'audit_events', service=True, params={'order':'created_at.desc','limit':'50'})
        config = await db(request, credentials.credentials, 'platform_settings', service=True)
        reports = await db(request, credentials.credentials, 'interview_reports', service=True, params={'select':'score','limit':'1000'})
        config[0]['model'] = resolve_model(config[0]['model'], settings.gemini_model)
        return {'users':users,'assignments':assignments,'events':events,'config':config[0], 'report_count':len(reports), 'average_score':round(sum(r['score'] for r in reports)/len(reports),1) if reports else None}

    @app.patch('/api/admin/users/{user_id}')
    async def change_role(user_id: UUID, change: RoleChange, request: Request, user: User, credentials: Auth):
        await role(request, credentials.credentials, user, ['admin'])
        if user_id == user.id: raise HTTPException(409, 'You cannot change your own admin role.')
        rows = await db(request, credentials.credentials, 'profiles', method='PATCH', service=True, params={'id':f'eq.{user_id}'}, body={'role':change.role}, prefer='return=representation')
        if not rows: raise HTTPException(404,'User not found.')
        await db(request, credentials.credentials, 'audit_events', method='POST', service=True, body={'actor_id':str(user.id),'action':f'Changed role of {user_id} to {change.role}'})
        return {'ok':True}

    @app.post('/api/admin/assignments')
    async def assign(change: Assignment, request: Request, user: User, credentials: Auth):
        await role(request, credentials.credentials, user, ['admin'])
        for identity, expected in [(change.candidate_id,'candidate'),(change.evaluator_id,'recruiter')]:
            rows = await db(request, credentials.credentials, 'profiles', service=True, params={'id':f'eq.{identity}','select':'role'})
            if not rows or rows[0]['role'] != expected: raise HTTPException(422,'Choose a candidate and an evaluator.')
        await db(request, credentials.credentials, 'evaluator_assignments', method='POST', service=True, params={'on_conflict':'candidate_id,evaluator_id'}, prefer='resolution=ignore-duplicates', body={'candidate_id':str(change.candidate_id),'evaluator_id':str(change.evaluator_id)})
        await db(request, credentials.credentials, 'audit_events', method='POST', service=True, body={'actor_id':str(user.id),'action':f'Assigned candidate {change.candidate_id} to {change.evaluator_id}'})
        return {'ok':True}

    @app.post('/api/admin/assignments/revoke')
    async def revoke(change: Assignment, request: Request, user: User, credentials: Auth):
        await role(request, credentials.credentials, user, ['admin'])
        await db(request, credentials.credentials, 'evaluator_assignments', method='DELETE', service=True, params={'candidate_id':f'eq.{change.candidate_id}','evaluator_id':f'eq.{change.evaluator_id}'})
        await db(request, credentials.credentials, 'audit_events', method='POST', service=True, body={'actor_id':str(user.id),'action':f'Revoked assignment {change.candidate_id} / {change.evaluator_id}'})
        return {'ok':True}

    @app.patch('/api/admin/config')
    async def configure(change: ConfigChange, request: Request, user: User, credentials: Auth):
        await role(request, credentials.credentials, user, ['admin'])
        await db(request, credentials.credentials, 'platform_settings', method='PATCH', service=True, params={'id':'eq.true'}, body=change.model_dump())
        await db(request, credentials.credentials, 'audit_events', method='POST', service=True, body={'actor_id':str(user.id),'action':'Updated AI configuration'})
        return {'ok':True}
