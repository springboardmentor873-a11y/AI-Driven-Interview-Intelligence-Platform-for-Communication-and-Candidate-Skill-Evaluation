
import API from "./auth";

export type InterviewDifficulty = "easy" | "medium" | "hard";

export type InterviewQuestionType =
  | "technical"
  | "behavioral"
  | "mixed";

// ==========================================
// GENERATE INTERVIEW QUESTIONS
// ==========================================

export interface GenerateInterviewQuestionsRequest {
  difficulty: InterviewDifficulty;
  question_count: number;
  question_type: InterviewQuestionType;
}

export interface InterviewQuestion {
  question_number: number;
  question: string;
  category: string;
  skill?: string;
  difficulty: InterviewDifficulty;
  expected_answer_points: string[];
}

export interface GenerateInterviewQuestionsResponse {
  message: string;
  candidate_id: number;
  resume_id: number;
  difficulty: InterviewDifficulty;
  question_type: InterviewQuestionType;
  total_questions: number;
  ai_provider?: string;
  questions: InterviewQuestion[];
}

export const generateInterviewQuestions = async (
  data: GenerateInterviewQuestionsRequest
): Promise<GenerateInterviewQuestionsResponse> => {
  const token = localStorage.getItem("access_token");

  if (!token) {
    throw new Error("Please login first");
  }

  const response = await API.post(
    "/api/interview-ai/generate-questions",
    data,
    {
      headers: {
        Authorization: `Bearer ${token}`,
      },
    }
  );

  return response.data;
};

// ==========================================
// AI INTERVIEW ANSWER EVALUATION
// ==========================================

export interface EvaluateInterviewAnswer {
  question_number: number;
  question: string;
  category: string;
  skill: string;
  difficulty: InterviewDifficulty;
  expected_answer_points: string[];
  answer: string;
}

export interface EvaluateInterviewAnswersRequest {
  session_id: number;
  questions: EvaluateInterviewAnswer[];
}

export interface QuestionEvaluation {
  question_number: number;
  skill: string;
  score: number;
  verdict: string;
  strengths: string[];
  missing_points: string[];
  feedback: string;
  improved_answer: string;
}

export interface SkillWiseScore {
  score: number;
  total_questions: number;
  rating: string;
}

export interface InterviewEvaluationResponse {
  message?: string;
  candidate_id?: number;
  session_id?: number;
  total_questions?: number;
  ai_provider?: string;

  overall_score: number;
  rating: string;

  category_scores: {
    communication: number;
    technical_relevance: number;
    professionalism: number;
    confidence: number | null;
  };

  question_evaluations: QuestionEvaluation[];

  skill_wise_scores: Record<string, SkillWiseScore>;

  overall_strengths: string[];
  areas_to_improve: string[];
  recommendations: string[];
}

export const evaluateInterviewAnswers = async (
  data: EvaluateInterviewAnswersRequest
): Promise<InterviewEvaluationResponse> => {
  const token = localStorage.getItem("access_token");

  if (!token) {
    throw new Error("Please login first");
  }

  const response = await API.post(
    "/api/interview-ai/evaluate-answers",
    data,
    {
      headers: {
        Authorization: `Bearer ${token}`,
      },
    }
  );

  return response.data;
};

// ==========================================
// COMMUNICATION ANALYSIS
// ==========================================

export interface CommunicationAnalysisResponse {
  session_id: number;

  communication_score: number | null;
  total_words: number;
  filler_count: number;
  filler_percentage: number;
  vocabulary_variety: number;

  filler_words: Record<string, number>;

  strengths: string[];
  suggestions: string[];

  grammar_feedback: string;
  clarity_feedback: string;

  improved_expressions: string[];
  overall_feedback: string;

  note?: string;
}

export const analyzeInterviewCommunication = async (
  sessionId: number
): Promise<CommunicationAnalysisResponse> => {
  const token = localStorage.getItem("access_token");

  if (!token) {
    throw new Error("Please login first");
  }

  const response = await API.post(
    "/api/interview-ai/analyze-communication",
    {
      session_id: sessionId,
    },
    {
      headers: {
        Authorization: `Bearer ${token}`,
      },
    }
  );

  return response.data;
};

// ==========================================
// AUDIO ANALYSIS
// ==========================================

export interface AudioPause {
  start: number;
  end: number;
  duration: number;
}

export interface AudioAnalysisResponse {
  status: string;

  audio_duration_seconds?: number;
  duration_seconds?: number;

  sample_rate?: number;
  channels?: number;

  estimated_speech_duration_seconds?: number;
  total_silence_seconds?: number;
  silence_percentage?: number;

  internal_pause_count?: number;
  long_pause_count?: number;
  average_internal_pause_seconds?: number;

  transcript_word_count?: number | null;
  speaking_rate_wpm?: number | null;

  long_pauses?: AudioPause[];

  limitations?: string[];
  message?: string;
}

// ==========================================
// INTERVIEW VIDEO ANALYSIS
// ==========================================

export interface VideoAnalysisResponse {
  status: string;

  duration_seconds: number;
  video_width: number;
  video_height: number;

  sample_interval_seconds: number;
  total_decoded_frames: number;
  sampled_frames: number;

  // Supports both old and new backend field names.
  face_detected_frames?: number;
  detected_frames?: number;

  face_visibility_percentage: number;

  average_face_position_movement: number;
  face_position_stability_score: number;

  visual_engagement_indicator: number | null;

  visual_indicators?: {
    eye_gaze_proxy?: unknown;
    facial_blendshape_indicators?: unknown;
  };

  facial_samples_analyzed?: number;

  limitations: string[];
}

export interface VideoAnalysisAPIResponse {
  message: string;
  session_id: number;

  video_analysis: VideoAnalysisResponse;

  audio_analysis?: AudioAnalysisResponse;

  evaluation?: InterviewEvaluationResponse;
}

export const analyzeInterviewVideo = async (
  sessionId: number
): Promise<VideoAnalysisAPIResponse> => {
  const response = await API.post(
    `/api/interview-sessions/${sessionId}/analyze-video`,
    {},
    {
      headers: {
        Authorization: `Bearer ${localStorage.getItem("access_token")}`,
      },
      timeout: 180000,
    }
  );

  return response.data;
};

// ==========================================
// INTERVIEW SESSION MANAGEMENT
// ==========================================

export type InterviewSessionStatus = "in_progress" | "completed";

export interface InterviewSessionCreateRequest {
  interview_type: string;
  difficulty: string;
  questions: InterviewQuestion[];
}

export interface InterviewSessionAnswer {
  question_number: number;
  answer: string;
  typed_answer?: string;
  spoken_transcript?: string;
}

export interface InterviewSessionUpdateRequest {
  answers?: InterviewSessionAnswer[];
  evaluation?: InterviewEvaluationResponse;
  status?: InterviewSessionStatus;
}

export interface InterviewSessionResponse {
  id: number;
  candidate_id: number;

  interview_type: string;
  difficulty: string;

  status: InterviewSessionStatus;

  questions: InterviewQuestion[] | null;
  answers: InterviewSessionAnswer[] | null;

  evaluation: (InterviewEvaluationResponse & {
    communication_analysis?: CommunicationAnalysisResponse;
    video_analysis?: VideoAnalysisResponse;
    audio_analysis?: AudioAnalysisResponse;
  }) | null;

  started_at: string;
  completed_at: string | null;
  created_at: string;
  updated_at: string | null;
}

// ==========================================
// SESSION AUTHENTICATION
// ==========================================

const getSessionAuthHeaders = () => {
  const token = localStorage.getItem("access_token");

  if (!token) {
    throw new Error("Please login first");
  }

  return {
    Authorization: `Bearer ${token}`,
  };
};

// ==========================================
// CREATE INTERVIEW SESSION
// ==========================================

export const createInterviewSession = async (
  data: InterviewSessionCreateRequest
): Promise<InterviewSessionResponse> => {
  const response = await API.post(
    "/api/interview-sessions/",
    data,
    {
      headers: getSessionAuthHeaders(),
    }
  );

  return response.data;
};

// ==========================================
// GET ALL CANDIDATE SESSIONS
// ==========================================

export const getMyInterviewSessions = async (): Promise<
  InterviewSessionResponse[]
> => {
  const response = await API.get(
    "/api/interview-sessions/my-sessions",
    {
      headers: getSessionAuthHeaders(),
    }
  );

  return response.data;
};

// ==========================================
// GET SINGLE INTERVIEW SESSION
// ==========================================

export const getInterviewSession = async (
  sessionId: number
): Promise<InterviewSessionResponse> => {
  const response = await API.get(
    `/api/interview-sessions/${sessionId}`,
    {
      headers: getSessionAuthHeaders(),
    }
  );

  return response.data;
};

// ==========================================
// UPDATE INTERVIEW SESSION
// ==========================================

export const updateInterviewSession = async (
  sessionId: number,
  data: InterviewSessionUpdateRequest
): Promise<InterviewSessionResponse> => {
  const response = await API.patch(
    `/api/interview-sessions/${sessionId}`,
    data,
    {
      headers: getSessionAuthHeaders(),
    }
  );

  return response.data;
};

// ==========================================
// RECRUITER INTERVIEW SESSIONS
// ==========================================

export interface RecruiterInterviewSessionResponse
  extends InterviewSessionResponse {
  candidate_name: string;
  candidate_email: string;
}

export const getAllCandidateSessions = async (): Promise<
  RecruiterInterviewSessionResponse[]
> => {
  const token = localStorage.getItem("access_token");

  if (!token) {
    throw new Error("Please login first");
  }

  const response = await API.get(
    "/api/interview-sessions/recruiter/all-sessions",
    {
      headers: {
        Authorization: `Bearer ${token}`,
      },
    }
  );

  return response.data;
};

// ==========================================
// GET SINGLE CANDIDATE INTERVIEW REPORT
// ==========================================

export const getCandidateInterviewReport = async (
  sessionId: number
): Promise<RecruiterInterviewSessionResponse> => {
  const sessions = await getAllCandidateSessions();

  const session = sessions.find(
    (item) => item.id === sessionId
  );

  if (!session) {
    throw new Error("Interview report not found.");
  }

  if (session.status !== "completed" || !session.evaluation) {
    throw new Error("Interview report is not available yet.");
  }

  return session;
};

// ==========================================
// INTERVIEW RECORDING UPLOAD
// ==========================================

export interface InterviewRecordingUploadResponse {
  message: string;
  session_id: number;
  filename: string;
  mime_type: string;
  file_size: number;
}

export const uploadInterviewRecording = async (
  sessionId: number,
  recordingBlob: Blob
): Promise<InterviewRecordingUploadResponse> => {
  const token = localStorage.getItem("access_token");

  if (!token) {
    throw new Error("Please login first");
  }

  const formData = new FormData();

  const extension = recordingBlob.type.includes("mp4")
    ? "mp4"
    : "webm";

  formData.append(
    "file",
    recordingBlob,
    `interview-${sessionId}.${extension}`
  );

  const response = await API.post(
    `/api/interview-sessions/${sessionId}/recording`,
    formData,
    {
      headers: {
        Authorization: `Bearer ${token}`,
        "Content-Type": "multipart/form-data",
      },
      timeout: 180000,
    }
  );

  return response.data;
};
