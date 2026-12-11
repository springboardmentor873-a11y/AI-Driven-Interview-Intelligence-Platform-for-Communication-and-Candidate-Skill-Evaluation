import json
from typing import Literal

import httpx
from fastapi import HTTPException
from pydantic import BaseModel, Field, ConfigDict, field_validator


class InterviewSetup(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    interview_type: Literal['technical', 'hr', 'behavioral', 'aptitude']
    difficulty: Literal['beginner', 'intermediate', 'advanced']
    target_role: str = Field(min_length=2, max_length=100)
    resume_context: str = Field(default='', max_length=6000)
    skills: list[str] = Field(default_factory=list, max_length=10)

    @field_validator('skills')
    @classmethod
    def valid_skills(cls, values):
        if any(not value.strip() or len(value) > 50 for value in values):
            raise ValueError('Skills must contain 1 to 50 characters.')
        return list(dict.fromkeys(value.strip() for value in values))


class Questions(BaseModel):
    questions: list[str] = Field(min_length=5, max_length=5)

    @field_validator('questions')
    @classmethod
    def valid_questions(cls, values):
        values = [value.strip() for value in values]
        if any(not value or len(value) > 1500 for value in values) or len(set(values)) != 5:
            raise ValueError('Expected five distinct bounded questions.')
        return values


async def generate_questions(client: httpx.AsyncClient, key: str, model: str, setup: InterviewSetup):
    from app.gemini import generate_json
    data = await generate_json(client, key, model,
        'Create exactly five distinct interview practice questions matching type, difficulty, role and skills. When reviewed resume context is supplied, use its concrete projects and experience to personalize relevant questions without inventing facts. No answers or scoring. Aptitude questions must be self-contained and solvable. Do not request sensitive personal information.',
        setup.model_dump(exclude={'resume_context'}) | ({'resume_context': setup.resume_context} if setup.resume_context else {}), Questions.model_json_schema())
    try:
        return Questions.model_validate(data).model_dump()
    except ValueError as exc:
        raise HTTPException(502, 'Gemini did not return five complete, distinct questions. Please retry.') from exc
