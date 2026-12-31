import uuid
from sqlalchemy import Column, String, Integer, Float, Text, ForeignKey, DateTime, func
from sqlalchemy.orm import relationship

from app.database.database import Base


class PracticeQuestion(Base):
    """
    Practice Questions Bank:
    Curated interview questions covering Behavioral (STAR), Technical, System Design, and Situational topics.
    """
    __tablename__ = "practice_questions"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    category = Column(String(50), nullable=False, index=True)  # Behavioral, Technical, System Design, Situational
    role_target = Column(String(100), default="All", nullable=False, index=True)  # Frontend, Backend, Full Stack, etc.
    difficulty = Column(String(30), default="Medium", nullable=False)  # Easy, Medium, Hard
    question_text = Column(Text, nullable=False)
    rubric_guide = Column(Text, nullable=True)  # STAR criteria or key topics to cover
    sample_answer = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    answers = relationship("InterviewAnswer", back_populates="question")

    def __repr__(self):
        return f"<PracticeQuestion id={self.id} category={self.category} difficulty={self.difficulty}>"


class InterviewSession(Base):
    """
    Interview Session:
    Tracks an interactive mock interview conducted by a candidate.
    Stores composite metrics, speaking cadence, STAR evaluation, and AI feedback.
    """
    __tablename__ = "interview_sessions"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(String(200), nullable=True)  # e.g., "Senior Backend Engineer - Technical Interview"
    role_title = Column(String(100), default="Full Stack Engineer", nullable=False)
    interview_type = Column(String(50), default="mixed", nullable=False)  # technical, hr, behavioral, skill_based, mixed
    difficulty = Column(String(30), default="Medium", nullable=False)
    duration_minutes = Column(Integer, default=30, nullable=False)
    status = Column(String(30), default="in_progress", nullable=False, index=True)  # in_progress, completed, abandoned

    # Source resume and dynamic questions
    resume_id = Column(String(36), ForeignKey("resumes.id", ondelete="SET NULL"), nullable=True)
    required_skills = Column(Text, nullable=True)  # JSON string of role required skills
    generated_questions = Column(Text, nullable=True)  # JSON string of generated questions with expected answer rubrics
    ai_provider = Column(String(50), default="smart_engine", nullable=False)  # 'smart_engine', 'gemini', 'openai'

    # Composite AI Scoring
    overall_score = Column(Float, default=0.0, nullable=False)
    cadence_wpm = Column(Float, default=0.0, nullable=False)
    clarity_score = Column(Float, default=0.0, nullable=False)
    star_score = Column(Float, default=0.0, nullable=False)
    behavioral_score = Column(Float, default=0.0, nullable=False)
    technical_score = Column(Float, default=0.0, nullable=False)
    filler_words_count = Column(Integer, default=0, nullable=False)

    # Detailed AI Insights (JSON string)
    strengths = Column(Text, nullable=True)
    improvements = Column(Text, nullable=True)
    recommendations = Column(Text, nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    scheduled_at = Column(DateTime(timezone=True), nullable=True)
    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)

    # Relationships
    user = relationship("User", back_populates="interview_sessions")
    answers = relationship("InterviewAnswer", back_populates="session", cascade="all, delete-orphan", order_by="InterviewAnswer.created_at")
    transcriptions = relationship("InterviewTranscription", back_populates="session", cascade="all, delete-orphan", order_by="InterviewTranscription.created_at")
    filler_analyses = relationship("FillerWordAnalysis", back_populates="session", cascade="all, delete-orphan", order_by="FillerWordAnalysis.created_at")
    vocal_analyses = relationship("VocalEmotionAnalysis", back_populates="session", cascade="all, delete-orphan", order_by="VocalEmotionAnalysis.created_at")
    eye_contact_analyses = relationship("EyeContactAnalysis", back_populates="session", cascade="all, delete-orphan", order_by="EyeContactAnalysis.created_at")
    evaluations = relationship("InterviewEvaluation", back_populates="session", cascade="all, delete-orphan", order_by="InterviewEvaluation.created_at")

    def __repr__(self):
        return f"<InterviewSession id={self.id} user_id={self.user_id} score={self.overall_score} status={self.status}>"


class InterviewAnswer(Base):
    """
    Interview Answer:
    A single question answer within an interview session.
    Contains voice transcript, speaking cadence (WPM), detected filler words, and individual AI rubric score.
    """
    __tablename__ = "interview_answers"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    session_id = Column(String(36), ForeignKey("interview_sessions.id", ondelete="CASCADE"), nullable=False, index=True)
    question_id = Column(String(36), ForeignKey("practice_questions.id", ondelete="SET NULL"), nullable=True)
    transcription_id = Column(String(36), ForeignKey("interview_transcriptions.id", ondelete="SET NULL"), nullable=True)
    question_text = Column(Text, nullable=False)
    category = Column(String(50), default="Behavioral", nullable=False)

    transcript = Column(Text, nullable=False)
    duration_seconds = Column(Integer, default=60, nullable=False)
    wpm = Column(Float, default=0.0, nullable=False)
    filler_count = Column(Integer, default=0, nullable=False)
    filler_words = Column(Text, nullable=True)  # JSON string of detected filler words

    score = Column(Float, default=0.0, nullable=False)
    ai_feedback = Column(Text, nullable=True)
    star_breakdown = Column(Text, nullable=True)  # JSON string with S, T, A, R sub-scores

    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    # Relationships
    session = relationship("InterviewSession", back_populates="answers")
    question = relationship("PracticeQuestion", back_populates="answers")
    transcription = relationship("InterviewTranscription", back_populates="answers")

    def __repr__(self):
        return f"<InterviewAnswer id={self.id} score={self.score} wpm={self.wpm}>"


class InterviewTranscription(Base):
    """
    Interview Transcription:
    Stores speech-to-text transcription segments produced during an interview session.
    Every transcription is linked to its interview session and corresponding question.
    Compatible with PostgreSQL and SQLite.
    """
    __tablename__ = "interview_transcriptions"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    session_id = Column(String(36), ForeignKey("interview_sessions.id", ondelete="CASCADE"), nullable=False, index=True)
    question_key = Column(String(100), nullable=True, index=True)  # Supports both PracticeQuestion UUIDs and dynamic AI question IDs
    question_index = Column(Integer, default=0, nullable=False)
    question_text = Column(Text, nullable=False)

    transcript_text = Column(Text, default="", nullable=False)
    audio_filename = Column(String(255), nullable=True)
    audio_mime_type = Column(String(100), nullable=True)
    audio_size_bytes = Column(Integer, default=0, nullable=False)
    duration_seconds = Column(Float, default=0.0, nullable=False)

    language = Column(String(20), default="en", nullable=False)
    stt_provider = Column(String(50), default="openai_whisper", nullable=False)  # openai_whisper, local_whisper, browser_speech_fallback
    confidence_score = Column(Float, nullable=True)
    word_count = Column(Integer, default=0, nullable=False)
    status = Column(String(30), default="completed", nullable=False, index=True)  # completed, empty, failed
    error_message = Column(Text, nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    # Relationships
    session = relationship("InterviewSession", back_populates="transcriptions")
    answers = relationship("InterviewAnswer", back_populates="transcription")

    def __repr__(self):
        return f"<InterviewTranscription id={self.id} session_id={self.session_id} provider={self.stt_provider} status={self.status}>"


class FillerWordAnalysis(Base):
    """
    AI Filler Word Detection Analysis:
    Stores filler-word counts, frequencies, percentages, and coaching feedback
    at either the individual answer scope or aggregate interview session scope.
    Compatible with PostgreSQL and SQLite.
    """
    __tablename__ = "filler_word_analyses"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    session_id = Column(String(36), ForeignKey("interview_sessions.id", ondelete="CASCADE"), nullable=False, index=True)
    answer_id = Column(String(36), ForeignKey("interview_answers.id", ondelete="CASCADE"), nullable=True, index=True)
    analysis_scope = Column(String(20), default="session", nullable=False, index=True)  # 'answer' or 'session'

    total_words = Column(Integer, default=0, nullable=False)
    total_filler_words = Column(Integer, default=0, nullable=False)
    filler_percentage = Column(Float, default=0.0, nullable=False)
    fillers_per_minute = Column(Float, default=0.0, nullable=False)
    severity_level = Column(String(20), default="excellent", nullable=False)  # excellent, good, moderate, high

    filler_frequency = Column(Text, default="{}", nullable=False)  # JSON dict: {word: count}
    most_frequent_fillers = Column(Text, default="[]", nullable=False)  # JSON list of ranked objects
    suggestions = Column(Text, default="[]", nullable=False)  # JSON list of feedback strings
    ai_summary = Column(Text, nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    # Relationships
    session = relationship("InterviewSession", back_populates="filler_analyses")

    def __repr__(self):
        return f"<FillerWordAnalysis id={self.id} scope={self.analysis_scope} total={self.total_filler_words} pct={self.filler_percentage}%>"


class VocalEmotionAnalysis(Base):
    """
    Vocal Characteristics & Estimated Tone Analysis (Consent-Gated):
    Stores uncertain AI acoustic estimates for interview coaching only.
    Never used as factual emotion judgment or standalone hiring decision.
    Compatible with PostgreSQL and SQLite.
    """
    __tablename__ = "vocal_emotion_analyses"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    session_id = Column(String(36), ForeignKey("interview_sessions.id", ondelete="CASCADE"), nullable=False, index=True)
    answer_id = Column(String(36), ForeignKey("interview_answers.id", ondelete="SET NULL"), nullable=True)
    question_index = Column(Integer, default=0, nullable=False)
    analysis_scope = Column(String(20), default="session", nullable=False, index=True)  # 'answer', 'session', 'consent'

    consent_granted = Column(Integer, default=0, nullable=False)  # 1 = opted in, 0 = not granted / revoked
    analysis_source = Column(String(50), default="webrtc_telemetry", nullable=False)

    speaking_confidence_indicator = Column(Float, default=0.0, nullable=False)
    vocal_energy_score = Column(Float, default=0.0, nullable=False)
    speech_variation_score = Column(Float, default=0.0, nullable=False)
    speaking_consistency_score = Column(Float, default=0.0, nullable=False)
    avg_energy_db = Column(Float, default=-60.0, nullable=False)
    silence_ratio = Column(Float, default=0.0, nullable=False)
    duration_seconds = Column(Float, default=0.0, nullable=False)

    estimated_tone_indicators = Column(Text, default="{}", nullable=False)  # JSON dict
    uncertainty_level = Column(String(20), default="moderate", nullable=False)
    disclaimer = Column(Text, nullable=True)
    feedback = Column(Text, default="[]", nullable=False)  # JSON list
    summary = Column(Text, nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    # Relationships
    session = relationship("InterviewSession", back_populates="vocal_analyses")

    def __repr__(self):
        return f"<VocalEmotionAnalysis id={self.id} scope={self.analysis_scope} consent={bool(self.consent_granted)}>"


class EyeContactAnalysis(Base):
    """
    Eye-Contact Tracking Analysis (Numerical Only — No Raw Video/Images):
    Stores aggregated numerical gaze-direction metrics computed locally in the browser
    via MediaPipe Face Landmarker. Compatible with PostgreSQL and SQLite.
    """
    __tablename__ = "eye_contact_analyses"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    session_id = Column(String(36), ForeignKey("interview_sessions.id", ondelete="CASCADE"), nullable=False, unique=True, index=True)
    consent_granted = Column(Integer, default=0, nullable=False)  # 1 = opted in
    tracker_engine = Column(String(60), default="mediapipe_face_landmarker", nullable=False)

    total_tracked_seconds = Column(Float, default=0.0, nullable=False)
    looking_at_camera_seconds = Column(Float, default=0.0, nullable=False)
    looking_away_seconds = Column(Float, default=0.0, nullable=False)
    face_missing_seconds = Column(Float, default=0.0, nullable=False)
    eye_contact_percentage = Column(Float, default=0.0, nullable=False)
    looking_away_count = Column(Integer, default=0, nullable=False)
    longest_away_seconds = Column(Float, default=0.0, nullable=False)
    engagement_level = Column(String(30), default="needs_focus", nullable=False)

    gaze_direction_counts = Column(Text, default="{}", nullable=False)  # JSON dict: center/left/right/up/down/face_not_detected
    suggestions = Column(Text, default="[]", nullable=False)  # JSON list
    privacy_note = Column(Text, nullable=True)
    summary = Column(Text, nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    # Relationships
    session = relationship("InterviewSession", back_populates="eye_contact_analyses")

    def __repr__(self):
        return f"<EyeContactAnalysis session_id={self.session_id} pct={self.eye_contact_percentage}%>"


class InterviewEvaluation(Base):
    """
    Comprehensive AI Interview Evaluation:
    Stores transparent weighted category scores, overall score, strengths, weaknesses,
    personalized AI feedback, and actionable recommendations.
    Associated with the candidate (user_id) and interview session (session_id).
    Compatible with PostgreSQL and SQLite.
    """
    __tablename__ = "interview_evaluations"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    session_id = Column(String(36), ForeignKey("interview_sessions.id", ondelete="CASCADE"), nullable=False, unique=True, index=True)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)

    overall_score = Column(Float, default=0.0, nullable=False)
    performance_tier = Column(String(40), default="Proficient", nullable=False)

    # Individual category scores (0-100)
    answer_relevance_score = Column(Float, default=0.0, nullable=False)
    keyword_skill_score = Column(Float, default=0.0, nullable=False)
    answer_completeness_score = Column(Float, default=0.0, nullable=False)
    communication_clarity_score = Column(Float, default=0.0, nullable=False)
    speech_pace_score = Column(Float, default=0.0, nullable=False)
    filler_word_control_score = Column(Float, default=0.0, nullable=False)

    scoring_weights = Column(Text, default="{}", nullable=False)  # JSON dict
    question_evaluations = Column(Text, default="[]", nullable=False)  # JSON list
    strengths = Column(Text, default="[]", nullable=False)  # JSON list
    weaknesses = Column(Text, default="[]", nullable=False)  # JSON list
    recommendations = Column(Text, default="[]", nullable=False)  # JSON list
    optional_context_notes = Column(Text, default="[]", nullable=False)  # JSON list (0% weight)
    ai_feedback = Column(Text, nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    # Relationships
    session = relationship("InterviewSession", back_populates="evaluations")

    def __repr__(self):
        return f"<InterviewEvaluation session_id={self.session_id} score={self.overall_score} tier={self.performance_tier}>"


class QuestionAnswerEvaluation(Base):
    """
    Question-Wise AI Answer Evaluation:
    Stores detailed per-question evaluation grounded in the candidate's actual interview transcript.
    Compatible with PostgreSQL and SQLite.
    """
    __tablename__ = "question_answer_evaluations"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    session_id = Column(String(36), ForeignKey("interview_sessions.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    question_index = Column(Integer, default=0, nullable=False)
    question_key = Column(String(100), nullable=True, index=True)

    question_text = Column(Text, nullable=False)
    category = Column(String(50), default="Technical", nullable=False)
    difficulty = Column(String(30), default="Intermediate", nullable=False)
    related_skill = Column(String(120), nullable=True)

    candidate_answer = Column(Text, default="", nullable=False)
    evaluation_status = Column(String(30), default="Unanswered", nullable=False)  # Correct, Partially Correct, Incorrect, Unanswered
    score_out_of_10 = Column(Float, default=0.0, nullable=False)

    criteria_scores = Column(Text, default="{}", nullable=False)  # JSON dict of 6 criteria scores (0-10)
    what_went_well = Column(Text, default="[]", nullable=False)  # JSON list
    what_was_missing = Column(Text, default="[]", nullable=False)  # JSON list
    technical_mistakes = Column(Text, default="[]", nullable=False)  # JSON list
    required_concepts = Column(Text, default="[]", nullable=False)  # JSON list
    improved_sample_answer = Column(Text, default="", nullable=False)
    improvement_suggestions = Column(Text, default="[]", nullable=False)  # JSON list
    evaluation_source = Column(String(80), default="deterministic_rubric", nullable=False)

    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    def __repr__(self):
        return f"<QuestionAnswerEvaluation session={self.session_id} q={self.question_index} status={self.evaluation_status} score={self.score_out_of_10}/10>"
