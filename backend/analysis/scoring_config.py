# The interview detail endpoint also shares these phrases with the live counters.
FILLER_PHRASES = (
    'um', 'uh', 'er', 'ah', 'like', 'you know', 'i mean', 'basically',
    'actually', 'sort of', 'kind of', 'so',
)

# Bounds for browser-reported summaries. At four samples per second, a
# two-minute question normally collects up to about 480 frames.
MAX_FACE_METRICS_BYTES = 1024
MAX_FACE_FRAMES = 600
RECOGNITION_CONFIDENCE_MAX = 1
PERCENT_MAX = 100

# Bounds for one batch of Gemini rubric judgments and its returned text.
AI_EVALUATION_WORKERS = 3
AI_EVALUATION_TIMEOUT_SECONDS = 45
AI_EVALUATION_NOTE_LIMIT = 3
AI_EVALUATION_NOTE_CHARS = 180
AI_EVALUATION_EVIDENCE_LIMIT = 2
AI_EVALUATION_EVIDENCE_WORDS = 15
AI_EVALUATION_EVIDENCE_CHARS = 300

# Allow enough time for the answer batch and a separate feedback request before
# a later POST can retry a pending assessment left behind by a stopped process.
ASSESSMENT_PENDING_TIMEOUT_SECONDS = 120

# Feedback bands select the rule-based text and keep model-written lists short.
FEEDBACK_STRENGTH_MIN = 75
FEEDBACK_WEAKNESS_BELOW = 60
FEEDBACK_NOTE_LIMIT = 3
FEEDBACK_LIST_MIN = 3
FEEDBACK_LIST_MAX = 5
FEEDBACK_TEXT_CHARS = 180

# Weights are in percentage points. When a signal is missing, the scorer
# divides by the weights that are still available.
SCORE_VERSION = 'practice-v1'
SCORE_DECIMAL_PLACES = 1
CATEGORY_WEIGHTS = {
    'communication': 30,
    'confidence': 25,
    'technical_relevance': 30,
    'professionalism': 15,
}
SUB_SCORE_WEIGHTS = {
    'communication': {'pace': 25, 'fillers': 25, 'clarity': 20, 'answer_length': 15, 'grammar': 15},
    'confidence': {'hesitation': 30, 'speaking_continuity': 25, 'eye_contact': 25, 'facial_engagement': 20},
    'technical_relevance': {'question_relevance': 100},
    'professionalism': {'time_management': 30, 'response_organisation': 30, 'professional_language': 20, 'etiquette': 20},
}
TECHNICAL_SIGNAL_WEIGHTS = {'ai_judgment': 60, 'topic_coverage': 40}

# Full marks within the pace band, with a fixed loss per word per minute outside it.
PACE_MIN_WPM = 110
PACE_MAX_WPM = 160
PACE_PENALTY_PER_WPM = 2
FILLER_PENALTY_PER_100_WORDS = 10
FULL_LENGTH_WORDS = 60
HESITATION_FULL_SCORE_SECONDS = 3
HESITATION_ZERO_SCORE_SECONDS = 15
CONTINUITY_FULL_SCORE_SHARE = 0.5
ORGANISATION_MIN_SENTENCES = 2
ORGANISATION_MIN_WORDS = 40
PROFESSIONAL_LANGUAGE_PENALTY = 20
PROFESSIONAL_LANGUAGE_WORDS = frozenset({'bruh', 'crap', 'damn', 'dude', 'fuck', 'gonna', 'shit', 'wanna'})

# Inclusive lower bounds, evaluated against the rounded overall score.
RATING_BANDS = (
    (90, 'Excellent'),
    (75, 'Good'),
    (60, 'Average'),
    (40, 'Needs improvement'),
    (0, 'Poor'),
)
