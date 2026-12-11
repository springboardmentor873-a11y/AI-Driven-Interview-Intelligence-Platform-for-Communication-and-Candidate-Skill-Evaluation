import asyncio
import json
from unittest.mock import AsyncMock
import httpx
import pytest
from fastapi import HTTPException
from app.gemini import generate_json, resolve_model, transcribe_recording, MAX_MEDIA_BYTES
from app.platform import ConfigChange, Feedback
from pydantic import ValidationError

def response(data):
    return httpx.Response(200, json={'candidates': [{'finishReason':'STOP', 'content': {'parts': [{'thought':True,'text':'private reasoning'}, {'text':json.dumps(data)}]}}]})

@pytest.mark.parametrize('status,expected', [(429,429),(401,503),(403,503),(404,503),(500,503)])
def test_provider_errors_are_sanitized(status,expected):
    client=AsyncMock(); client.post.return_value=httpx.Response(status,text='secret-provider-message')
    with pytest.raises(HTTPException) as exc:
        asyncio.run(generate_json(client,'secret','gemini-test','instruction',{},{}))
    assert exc.value.status_code==expected
    assert 'secret' not in exc.value.detail

@pytest.mark.parametrize('payload', [{}, {'promptFeedback':{'blockReason':'SAFETY'}}, {'candidates':[{'finishReason':'MAX_TOKENS'}]}, {'candidates':[{'finishReason':'STOP','content':{'parts':[{'text':'not JSON'}]}}]}])
def test_incomplete_and_blocked_outputs(payload):
    client=AsyncMock(); client.post.return_value=httpx.Response(200,json=payload)
    with pytest.raises(HTTPException) as exc:
        asyncio.run(generate_json(client,'key','gemini-test','instruction',{},{}))
    assert exc.value.status_code==502

def test_transcription_preserves_audio_and_ignores_thoughts():
    client=AsyncMock(); client.post.return_value=response({'text':'Um, hello.'})
    assert asyncio.run(transcribe_recording(client,'key','gemini-test',b'abc','video/webm'))=='Um, hello.'
    part=client.post.call_args.kwargs['json']['contents'][0]['parts'][1]
    assert part['inlineData']=={'mimeType':'video/webm','data':'YWJj'}

def test_missing_key_and_oversized_media_never_send():
    client=AsyncMock()
    for key,media,status in [('',None,503),('key',(b'x'*(MAX_MEDIA_BYTES+1),'audio/webm'),413)]:
        with pytest.raises(HTTPException) as exc:
            asyncio.run(generate_json(client,key,'gemini-test','instruction',{}, {},media))
        assert exc.value.status_code==status
    client.post.assert_not_called()

def test_existing_model_migrates_without_changing_pause_setting():
    assert resolve_model('gpt-old','gemini-test')=='gemini-test'
    assert resolve_model('gemini-custom','gemini-test')=='gemini-custom'
    with pytest.raises(ValidationError): ConfigChange(ai_enabled=True,model='gpt-old')

def test_feedback_dimensions_remain_validated():
    with pytest.raises(ValidationError):
        Feedback(communication=101,relevance=80,organization=70,summary='test',strengths=['one'],improvements=['two'],practice_plan=['three'])
