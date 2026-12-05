
from pydantic import BaseModel


class AIConfigurationUpdate(BaseModel):
    ai_resume_extraction_enabled: bool


class AIConfigurationResponse(BaseModel):
    ai_resume_extraction_enabled: bool
    provider: str
    model: str
    api_key_configured: bool
