"""Read-only integration checks. --ai sends synthetic text and consumes Gemini quota."""
import argparse
import asyncio
import json
import httpx
from fastapi import HTTPException
from app.main import settings
from app.resume_ai import analyze_resume_text
from app.interviews import InterviewSetup, generate_questions
from app.gemini import generate_json, resolve_model
from app.platform import Feedback, feedback_schema

async def main(ai, override_model=None, only=None):
    results={}
    model=settings.gemini_model
    async with httpx.AsyncClient(timeout=15) as client:
        headers={'apikey':settings.supabase_service_role_key,'Authorization':f'Bearer {settings.supabase_service_role_key}'}
        for table in ['profiles','interview_sessions','interview_reports','interview_observations','resume_analyses','notifications']:
            try:
                r=await client.get(settings.supabase_url.rstrip('/')+'/rest/v1/'+table,headers=headers,params={'select':'id' if table not in ('resume_analyses','interview_observations') else '*','limit':0})
                results[table]=r.status_code
            except httpx.RequestError: results[table]='network unavailable'
        try:
            r=await client.get(settings.supabase_url.rstrip('/')+'/rest/v1/platform_settings',headers=headers)
            r.raise_for_status(); model=resolve_model(r.json()[0]['model'],model)
        except Exception: results['model_configuration']='could not read stored setting'
        if override_model: model=resolve_model(override_model)
        if ai:
            async def run(name,operation):
                try:
                    await operation(); results[name]='passed'
                except HTTPException as e: results[name]={'status':e.status_code,'detail':e.detail}
                except Exception as e: results[name]={'error_type':type(e).__name__}
                print(json.dumps({name:results[name]}),flush=True)
            async def questions():
                await generate_questions(client,settings.gemini_api_key,model,InterviewSetup(interview_type='technical',difficulty='beginner',target_role='Python developer',skills=['Python'],resume_context='Built a Python API with unit tests.'))
            async def resume():
                await analyze_resume_text(client,settings.gemini_api_key,model,'Example resume. Developer at Example Labs, 2024. Built a Python API with unit tests. Education: BSc Computer Science at Example College, 2023. Skills: Python, SQL, Git.')
            async def feedback():
                data=await generate_json(client,settings.gemini_api_key,override_model or settings.gemini_feedback_model or model,'Give concise practice feedback for five answers. Score communication, relevance and organization 0-100. Explain each of those three scores. Return five answer_feedback entries numbered 1 through 5 with grammar, completeness and exercise. Do not infer confidence or emotions.',{'questions':['Explain a Python list.','Explain a SQL join.','Why unit tests?','Describe Git branches.','How do you debug?'],'answers':['A list is a mutable ordered collection.','A join combines related rows using a matching key.','Unit tests verify small units and catch regressions.','Branches let us isolate work and merge reviewed changes.','I reproduce the bug, inspect logs, isolate the cause and add a regression test.']},feedback_schema())
                Feedback.model_validate(data)
            if only in (None,'questions'): await run('gemini_questions',questions)
            if only in (None,'resume'): await run('gemini_resume',resume)
            if only in (None,'feedback'): await run('gemini_feedback',feedback)
    print(json.dumps(results,indent=2))

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--ai',action='store_true');parser.add_argument('--model');parser.add_argument('--only',choices=['questions','resume','feedback'])
    args=parser.parse_args()
    asyncio.run(main(args.ai,args.model,args.only))
