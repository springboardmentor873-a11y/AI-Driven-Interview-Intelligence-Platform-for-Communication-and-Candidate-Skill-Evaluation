"""Evidence-bound resume extraction; no ability ratings or hiring decisions."""
from typing import Annotated
from pydantic import BaseModel, ConfigDict, Field
from app.gemini import generate_json

ShortText = Annotated[str, Field(min_length=1, max_length=300)]

class Experience(BaseModel):
    model_config = ConfigDict(extra='forbid')
    role: str = Field(max_length=150)
    organization: str = Field(max_length=150)
    dates: str = Field(max_length=100)
    evidence: str = Field(min_length=1, max_length=600)

class Education(BaseModel):
    model_config = ConfigDict(extra='forbid')
    qualification: str = Field(max_length=200)
    institution: str = Field(max_length=200)
    dates: str = Field(max_length=100)

class ResumeAnalysis(BaseModel):
    model_config = ConfigDict(extra='forbid')
    summary: str = Field(min_length=1, max_length=2000)
    skills: list[Annotated[str, Field(min_length=1, max_length=50)]] = Field(max_length=30)
    technologies: list[ShortText] = Field(max_length=30)
    experience: list[Experience] = Field(max_length=15)
    education: list[Education] = Field(max_length=10)
    improvements: list[ShortText] = Field(max_length=8)

async def analyze_resume_text(client, key, model, text):
    data = await generate_json(client, key, model,
        'Extract only facts explicitly present in this resume. Do not infer proficiency, personality, protected traits, or hiring suitability. Omit contact details and identifiers from the summary. Use empty lists or empty strings for missing facts. Each experience evidence must be a short verbatim excerpt. Suggest concrete resume-writing improvements, not invented achievements.',
        {'resume_text': text[:40000]}, ResumeAnalysis.model_json_schema())
    result = ResumeAnalysis.model_validate(data)
    # Reject unsupported quoted experience rather than presenting it as fact.
    normalized = ' '.join(text.split()).casefold()
    if any(' '.join(item.evidence.split()).casefold() not in normalized for item in result.experience):
        raise ValueError('Experience evidence was not found in the resume.')
    return result.model_dump()
