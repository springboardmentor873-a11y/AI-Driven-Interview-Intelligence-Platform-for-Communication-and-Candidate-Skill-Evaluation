import json
from datetime import datetime
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field


class PracticeQuestionBase(BaseModel):
    category: str = Field(..., example="Behavioral")
    role_target: str = Field(default="All", example="Full Stack Engineer")
    difficulty: str = Field(default="Medium", example="Medium")
    question_text: str = Field(..., example="Tell me about a time you resolved a critical production outage.")
    rubric_guide: Optional[str] = Field(None, example="Evaluate Situation, Task, Action, and quantifiable Result (STAR).")
    sample_answer: Optional[str] = None


class PracticeQuestionCreate(PracticeQuestionBase):
    pass


class PracticeQuestionResponse(PracticeQuestionBase):
    id: str
    created_at: datetime

    class Config:
        from_attributes = True


class InterviewSessionStartRequest(BaseModel):
    role_title: str = Field(default="Full Stack Engineer", example="Frontend Engineer")
    difficulty: str = Field(default="Medium", example="Medium")
    questions_count: int = Field(default=3, ge=1, le=10)


class InterviewAnswerSubmitRequest(BaseModel):
    question_id: Optional[str] = None
    question_text: str
    category: str = "Behavioral"
    transcript: str = Field(..., min_length=1, example="In my previous role, our primary payment gateway crashed...")
    duration_seconds: int = Field(default=60, ge=5, le=600)
    transcription_id: Optional[str] = None


class InterviewAnswerResponse(BaseModel):
    id: str
    session_id: str
    question_id: Optional[str] = None
    transcription_id: Optional[str] = None
    question_text: str
    category: str
    transcript: str
    duration_seconds: int
    wpm: float
    filler_count: int
    filler_words: List[str] = []
    score: float
    ai_feedback: str
    star_breakdown: Optional[Dict[str, Any]] = None
    created_at: datetime

    class Config:
        from_attributes = True


class InterviewSessionResponse(BaseModel):
    id: str
    user_id: str
    role_title: str
    difficulty: str
    status: str
    overall_score: float
    cadence_wpm: float
    clarity_score: float
    star_score: float
    behavioral_score: float
    technical_score: float
    filler_words_count: int
    created_at: datetime
    completed_at: Optional[datetime] = None
    answers: List[InterviewAnswerResponse] = []

    class Config:
        from_attributes = True


class AssessmentReportResponse(BaseModel):
    session_id: str
    candidate_name: str
    role_title: str
    difficulty: str
    completed_at: Optional[datetime] = None
    overall_score: float
    status: str
    metrics: Dict[str, Any]
    strengths: List[str]
    improvements: List[str]
    recommendations: List[str]
    questions_evaluated: List[Dict[str, Any]]


# =====================================================================
# Milestone 2: AI Interview Generation Engine Schemas
# =====================================================================

class GeneratedQuestionItem(BaseModel):
    id: str = Field(..., example="q-8b29f-01")
    question_text: str = Field(..., example="Given your experience with FastAPI and PostgreSQL, how would you design an async connection pool to handle 10,000 req/sec?")
    category: str = Field(..., example="Technical")
    difficulty: str = Field(..., example="Senior")
    related_skill: str = Field(..., example="FastAPI")
    expected_answer_points: Optional[List[str]] = Field(
        default=[],
        example=[
            "Explains asynchronous event loops and connection pooling.",
            "Discusses asyncpg or SQLAlchemy async engine configurations.",
            "Addresses backpressure, connection starvation, and read-replica strategies."
        ]
    )
    candidate_context_used: Optional[str] = Field(None, example="Derived from candidate's FastAPI and PostgreSQL resume experience")


class InterviewGenerationRequest(BaseModel):
    job_role: str = Field(..., min_length=2, example="Full Stack Engineer")
    required_skills: List[str] = Field(default=[], example=["Python", "FastAPI", "React", "PostgreSQL", "Docker"])
    difficulty: str = Field(default="Medium", example="Medium")  # Easy/Entry, Medium/Mid, Hard/Senior, Lead
    interview_type: str = Field(default="mixed", example="mixed")  # technical, hr, behavioral, skill_based, mixed
    number_of_questions: int = Field(default=5, ge=1, le=15, example=5)
    duration_minutes: int = Field(default=30, ge=10, le=120, example=30)
    resume_id: Optional[str] = None
    candidate_id: Optional[str] = None  # Recruiter generating for candidate


class InterviewPreviewQuestion(BaseModel):
    id: str
    question_text: str
    category: str
    difficulty: str
    related_skill: str


class InterviewPreviewResponse(BaseModel):
    session_id: str
    title: str
    job_role: str
    interview_type: str
    difficulty: str
    duration_minutes: int
    number_of_questions: int
    ai_provider: str
    resume_name: Optional[str] = None
    questions: List[InterviewPreviewQuestion]


class InterviewGenerationResponse(BaseModel):
    session_id: str
    title: str
    job_role: str
    interview_type: str
    difficulty: str
    duration_minutes: int
    number_of_questions: int
    ai_provider: str
    questions: List[GeneratedQuestionItem]


class ActiveInterviewSessionState(BaseModel):
    session_id: str
    title: str
    role_title: str
    difficulty: str
    interview_type: str
    duration_minutes: int
    status: str
    created_at: datetime
    started_at: Optional[datetime] = None
    scheduled_at: Optional[datetime] = None
    questions: List[Dict[str, Any]]
    submitted_answers: List[Dict[str, Any]]
    current_question_index: int


class InterviewSessionScheduleRequest(BaseModel):
    job_role: str = Field(..., min_length=2, example="Full Stack Engineer")
    scheduled_at: datetime = Field(..., example="2026-11-26T10:00:00Z")
    required_skills: List[str] = Field(default=[], example=["Python", "FastAPI", "React"])
    difficulty: str = Field(default="Medium", example="Medium")
    interview_type: str = Field(default="mixed", example="mixed")
    number_of_questions: int = Field(default=5, ge=1, le=15)
    duration_minutes: int = Field(default=30, ge=10, le=120)
    resume_id: Optional[str] = None
    candidate_id: Optional[str] = None


class InterviewSessionStatusResponse(BaseModel):
    session_id: str
    status: str
    started_at: Optional[datetime] = None
    scheduled_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    message: str


class InterviewSessionSummary(BaseModel):
    session_id: str
    title: str
    role_title: str
    interview_type: str
    difficulty: str
    status: str
    duration_minutes: int
    overall_score: float
    total_questions: int
    total_answers: int
    created_at: Optional[str] = None
    scheduled_at: Optional[str] = None
    started_at: Optional[str] = None
    completed_at: Optional[str] = None
    candidate_name: Optional[str] = None
    candidate_email: Optional[str] = None


# =====================================================================
# Speech-to-Text (STT) Transcription Schemas
# =====================================================================

class TranscriptionResponse(BaseModel):
    id: str
    session_id: str
    question_key: Optional[str] = None
    question_index: int = 0
    question_text: str
    transcript_text: str
    audio_filename: Optional[str] = None
    audio_mime_type: Optional[str] = None
    audio_size_bytes: int = 0
    duration_seconds: float = 0.0
    language: str = "en"
    stt_provider: str
    confidence_score: Optional[float] = None
    word_count: int = 0
    status: str  # completed, empty, failed
    message: Optional[str] = None
    error_message: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


class STTStatusResponse(BaseModel):
    available: bool
    active_provider: str
    whisper_api_configured: bool
    local_whisper_installed: bool
    browser_fallback_supported: bool = True
    whisper_model: str
    language: str
    max_audio_size_mb: int
    supported_extensions: List[str]
    message: str


# =====================================================================
# AI Filler Word Detection Schemas
# =====================================================================

class FillerWordItem(BaseModel):
    word: str
    count: int
    percentage_of_fillers: float
    rate_per_100_words: float


class FillerWordAnalyzeTextRequest(BaseModel):
    transcript: str = Field(..., min_length=1, example="Um, so I basically built like a FastAPI service, you know.")
    duration_seconds: float = Field(default=60.0, ge=0.0, le=3600.0)


class FillerWordAnalysisResponse(BaseModel):
    id: Optional[str] = None
    session_id: Optional[str] = None
    answer_id: Optional[str] = None
    analysis_scope: str = "session"
    total_words: int = 0
    total_filler_words: int = 0
    filler_percentage: float = 0.0
    fillers_per_minute: float = 0.0
    severity_level: str = "excellent"
    filler_frequency: Dict[str, int] = {}
    most_frequent_fillers: List[FillerWordItem] = []
    suggestions: List[str] = []
    ai_summary: Optional[str] = None
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# =====================================================================
# Vocal Characteristics / Emotion Recognition (Consent-Gated) Schemas
# =====================================================================

class VocalConsentRequest(BaseModel):
    consent_granted: bool = Field(..., description="Explicit candidate opt-in for vocal characteristics analysis")


class VocalTelemetryInput(BaseModel):
    avg_rms: float = Field(default=0.0, ge=0.0, le=1.0)
    peak_rms: float = Field(default=0.0, ge=0.0, le=1.0)
    rms_std: float = Field(default=0.0, ge=0.0, le=1.0)
    zcr_mean: float = Field(default=0.0, ge=0.0, le=1.0)
    zcr_std: float = Field(default=0.0, ge=0.0, le=1.0)
    silence_ratio: float = Field(default=0.0, ge=0.0, le=1.0)
    duration_seconds: float = Field(default=0.0, ge=0.0, le=3600.0)


class VocalAnalysisSubmitRequest(BaseModel):
    question_index: int = Field(default=0, ge=0)
    answer_id: Optional[str] = None
    consent_granted: bool = Field(default=False)
    telemetry: VocalTelemetryInput


class VocalEmotionAnalysisResponse(BaseModel):
    id: Optional[str] = None
    session_id: str
    answer_id: Optional[str] = None
    question_index: int = 0
    analysis_scope: str = "session"
    consent_granted: bool = False
    analysis_source: str = "webrtc_telemetry"
    speaking_confidence_indicator: float = 0.0
    vocal_energy_score: float = 0.0
    speech_variation_score: float = 0.0
    speaking_consistency_score: float = 0.0
    avg_energy_db: float = -60.0
    silence_ratio: float = 0.0
    duration_seconds: float = 0.0
    estimated_tone_indicators: Dict[str, float] = {}
    uncertainty_level: str = "high"
    disclaimer: str
    feedback: List[str] = []
    summary: Optional[str] = None
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# =====================================================================
# Eye-Contact Tracking Schemas (Numerical Only — No Raw Video/Images)
# =====================================================================

class EyeContactMetricsSubmitRequest(BaseModel):
    consent_granted: bool = Field(default=False, description="Explicit webcam permission and tracking opt-in")
    tracker_engine: str = Field(default="mediapipe_face_landmarker", max_length=60)
    total_tracked_seconds: float = Field(default=0.0, ge=0.0, le=14400.0)
    looking_at_camera_seconds: float = Field(default=0.0, ge=0.0, le=14400.0)
    looking_away_seconds: float = Field(default=0.0, ge=0.0, le=14400.0)
    face_missing_seconds: float = Field(default=0.0, ge=0.0, le=14400.0)
    looking_away_count: int = Field(default=0, ge=0, le=10000)
    longest_away_seconds: float = Field(default=0.0, ge=0.0, le=14400.0)
    gaze_direction_counts: Dict[str, int] = Field(default_factory=dict)


class EyeContactAnalysisResponse(BaseModel):
    id: Optional[str] = None
    session_id: str
    consent_granted: bool = False
    tracker_engine: str = "mediapipe_face_landmarker"
    total_tracked_seconds: float = 0.0
    looking_at_camera_seconds: float = 0.0
    looking_away_seconds: float = 0.0
    face_missing_seconds: float = 0.0
    eye_contact_percentage: float = 0.0
    looking_away_count: int = 0
    longest_away_seconds: float = 0.0
    engagement_level: str = "needs_focus"
    gaze_direction_counts: Dict[str, int] = {}
    suggestions: List[str] = []
    privacy_note: str
    summary: Optional[str] = None
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# =====================================================================
# Comprehensive AI Interview Evaluation Engine Schemas
# =====================================================================

class EvaluationRunRequest(BaseModel):
    custom_weights: Optional[Dict[str, float]] = Field(
        default=None,
        description="Optional custom scoring weights for answer_relevance, keyword_skill_match, answer_completeness, communication_clarity, speech_pace, filler_word_control.",
    )


class InterviewEvaluationResponse(BaseModel):
    id: Optional[str] = None
    session_id: str
    user_id: str
    overall_score: float = 0.0
    performance_tier: str = "Proficient"
    scoring_weights: Dict[str, float] = {}
    category_scores: Dict[str, float] = {}
    question_evaluations: List[Dict[str, Any]] = []
    strengths: List[str] = []
    weaknesses: List[str] = []
    recommendations: List[str] = []
    optional_context_notes: List[str] = []
    ai_feedback: Optional[str] = None
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# =====================================================================
# Candidate Analytics Dashboard Schemas
# =====================================================================

class CandidateAnalyticsResponse(BaseModel):
    candidate_name: str
    filter_start_date: Optional[str] = None
    filter_end_date: Optional[str] = None
    summary: Dict[str, Any] = {}
    weighted_pillars: Dict[str, Any] = {}
    communication: Dict[str, Any] = {}
    communication_analysis: Dict[str, Any] = {}
    confidence_analysis: Dict[str, Any] = {}
    comparison: Dict[str, Any] = {}
    rating_distribution: Dict[str, int] = {}
    filler_stats: Dict[str, Any] = {}
    category_averages: Dict[str, float] = {}
    strongest_skills: List[str] = []
    weakest_skills: List[str] = []
    recommendations: List[str] = []
    score_trend: List[Dict[str, Any]] = []
    skill_trend: List[Dict[str, Any]] = []
    sessions: List[Dict[str, Any]] = []



