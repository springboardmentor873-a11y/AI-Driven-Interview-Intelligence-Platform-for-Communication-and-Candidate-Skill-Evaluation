import asyncio
from unittest.mock import AsyncMock
import pytest
from app.resume_ai import analyze_resume_text

def result(evidence):
    return {'summary':'Developer with Python experience.', 'skills':['Python'], 'technologies':['Python'], 'experience':[{'role':'Developer','organization':'Example','dates':'2024','evidence':evidence}], 'education':[], 'improvements':['Add project outcomes.']}

def test_resume_rejects_invented_experience(monkeypatch):
    monkeypatch.setattr('app.resume_ai.generate_json',AsyncMock(return_value=result('Led a team of 40')))
    with pytest.raises(ValueError, match='evidence'):
        asyncio.run(analyze_resume_text(None,'key','model','Built a Python API'))

def test_resume_accepts_evidence_across_pdf_line_breaks(monkeypatch):
    monkeypatch.setattr('app.resume_ai.generate_json',AsyncMock(return_value=result('Built a Python API')))
    parsed=asyncio.run(analyze_resume_text(None,'key','model','Built a Python\nAPI'))
    assert parsed['skills']==['Python']

def test_resume_rejects_unbounded_model_output(monkeypatch):
    data=result('Built a Python API');data['summary']='x'*2001
    monkeypatch.setattr('app.resume_ai.generate_json',AsyncMock(return_value=data))
    with pytest.raises(ValueError):
        asyncio.run(analyze_resume_text(None,'key','model','Built a Python API'))
