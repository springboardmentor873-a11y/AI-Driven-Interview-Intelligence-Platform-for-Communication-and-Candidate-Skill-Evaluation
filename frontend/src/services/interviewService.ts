
import api from "./api";

export type InterviewType =
  | "Technical"
  | "HR"
  | "Behavioral"
  | "Aptitude";

export type Difficulty =
  | "Beginner"
  | "Intermediate"
  | "Advanced";

export interface InterviewGenerationRequest {
  interview_type: InterviewType;
  difficulty: Difficulty;
  domain: string;
  question_count: 5 | 10 | 15;
  resume_id?: number | null;
  template_id?: number | null;
}

export interface InterviewTemplate {
  id: number;
  title: string;
  interview_type: InterviewType;
  difficulty: Difficulty;
  domain: string;
  question_count: number;
  created_at: string;
  attempted: boolean;
  session_id: number | null;
  attempt_status: "not_started" | "active" | "completed";
}

export interface RecruiterInterviewTemplate {
  id: number;
  title: string;
  interview_type: InterviewType;
  difficulty: Difficulty;
  domain: string;
  question_count: number;
  is_active: boolean;
  created_at: string;
}

export interface InterviewTemplatesResponse {
  total_templates: number;
  templates: InterviewTemplate[];
}

export interface GeneratedQuestion {
  question_number: number;
  category: string;
  question: string;
  expected_answer_points: string[];
}

export interface InterviewGenerationResponse {
  message: string;
  session_id: number;
  template_id?: number | null;
  interview_type: InterviewType;
  difficulty: Difficulty;
  domain: string;
  question_count: number;
  resume_id: number | null;
  questions: GeneratedQuestion[];
}

export interface SavedInterviewAnswer {
  question_number: number;
  question: string;
  answer_text: string;
  submitted_at: string | null;
}

export interface InterviewEvaluation {
  communication_score: number;
  confidence_score: number | null;
  technical_relevance_score: number;
  professionalism_score: number;
  overall_score: number | null;
  evaluation_status: string;
  strengths: string[];
  weaknesses: string[];
  improvement_suggestions: string[];
  practice_recommendations: string[];
  created_at: string | null;
}

export interface InterviewSessionResponse {
  session_id: number;
  interview_type: InterviewType;
  difficulty: Difficulty;
  domain: string;
  question_count: number;
  status: string;
  created_at: string | null;
  completed_at: string | null;
  questions: GeneratedQuestion[];
  answers: SavedInterviewAnswer[];
  evaluation: InterviewEvaluation | null;
}

/**
 * Observable camera-tracking measurements.
 * These indicate camera-facing observations, not actual attention
 * or psychological confidence.
 */
export interface CameraTrackingEvidence {
  total_samples: number;
  face_detected_samples: number;
  valid_gaze_samples: number;
  camera_facing_samples: number;
  face_detection_rate: number;
  camera_facing_rate: number;
}

/**
 * Speech measurements derived from recognized spoken transcripts.
 * These measurements do not include manually typed answers.
 */
export interface SpeechDeliveryEvidence {
  recorded_answer_count: number;
  total_word_count: number;
  filler_word_count: number;
  fillers_per_100_words: number;
}

export interface InterviewDeliveryEvidence {
  camera_tracking: CameraTrackingEvidence;
  speech: SpeechDeliveryEvidence;
}

export interface AnswerSubmissionRequest {
  question_number: number;
  answer_text: string;
  delivery_evidence?: InterviewDeliveryEvidence;
}

export interface AnswerSubmissionResponse {
  message: string;
  session_id: number;
  question_number: number;
  submitted_count: number;
  total_questions: number;
  status: string;
  evaluation_status?: string;
}

const getAuthHeaders = () => {
  const token = sessionStorage.getItem("access_token");

  if (!token) {
    throw new Error("Authentication required. Please log in again.");
  }

  return {
    Authorization: `Bearer ${token}`,
  };
};

// Generate a new interview.
export const generateInterview = async (
  request: InterviewGenerationRequest
): Promise<InterviewGenerationResponse> => {
  const response = await api.post<InterviewGenerationResponse>(
    "/api/interviews/generate",
    request,
    {
      headers: getAuthHeaders(),
    }
  );

  return response.data;
};

// Get templates created by recruiters and available to candidates.
export const getAvailableInterviewTemplates =
  async (): Promise<InterviewTemplatesResponse> => {
    const response = await api.get<InterviewTemplatesResponse>(
      "/api/interview-templates",
      {
        headers: getAuthHeaders(),
      }
    );

    return response.data;
  };

// Restore an existing interview session.
export const getInterviewSession = async (
  sessionId: number
): Promise<InterviewSessionResponse> => {
  const response = await api.get<InterviewSessionResponse>(
    `/api/interviews/sessions/${sessionId}`,
    {
      headers: getAuthHeaders(),
    }
  );

  return response.data;
};

// Submit an interview answer.
export const submitInterviewAnswer = async (
  sessionId: number,
  request: AnswerSubmissionRequest
): Promise<AnswerSubmissionResponse> => {
  const response = await api.post<AnswerSubmissionResponse>(
    `/api/interviews/sessions/${sessionId}/answers`,
    request,
    {
      headers: getAuthHeaders(),
    }
  );

  return response.data;
};

export interface InterviewHistoryItem {
  session_id: number;
  interview_type: InterviewType;
  difficulty: Difficulty;
  domain: string;
  question_count: number;
  submitted_count: number;
  status: string;
  created_at: string | null;
  completed_at: string | null;
}

export interface InterviewHistoryResponse {
  total_interviews: number;
  interviews: InterviewHistoryItem[];
}

export const getInterviewHistory =
  async (): Promise<InterviewHistoryResponse> => {
    const response = await api.get<InterviewHistoryResponse>(
      "/api/interviews/history",
      {
        headers: getAuthHeaders(),
      }
    );

    return response.data;
  };

export interface CandidateScoreHistoryItem {
  session_id: number;
  date: string | null;
  interview_type: InterviewType;
  domain: string;
  overall_score: number | null;
  communication_score: number | null;
  technical_relevance_score: number | null;
  professionalism_score: number | null;
  experimental_delivery_indicator: number | null;
}

export interface CandidatePerformanceAnalytics {
  total_evaluated_interviews: number;
  average_overall_score: number | null;
  average_communication_score: number | null;
  average_technical_relevance_score: number | null;
  average_professionalism_score: number | null;
  average_experimental_delivery_indicator: number | null;
  score_history: CandidateScoreHistoryItem[];
}

export const getCandidatePerformanceAnalytics =
  async (): Promise<CandidatePerformanceAnalytics> => {
    const response = await api.get<CandidatePerformanceAnalytics>(
      "/api/interviews/analytics",
      {
        headers: getAuthHeaders(),
      }
    );

    return response.data;
  };

// Download an interview PDF report.
export const downloadInterviewReport = async (
  sessionId: number
): Promise<void> => {
  const response = await api.get(
    `/api/interviews/sessions/${sessionId}/report`,
    {
      headers: getAuthHeaders(),
      responseType: "blob",
    }
  );

  const blob = new Blob([response.data], {
    type: "application/pdf",
  });

  const downloadUrl = window.URL.createObjectURL(blob);
  const link = document.createElement("a");

  link.href = downloadUrl;
  link.download = `SmartHire_Interview_Report_${sessionId}.pdf`;

  document.body.appendChild(link);
  link.click();
  link.remove();

  window.URL.revokeObjectURL(downloadUrl);
};

export interface RecruiterTemplateCreateRequest {
  title: string;
  interview_type: InterviewType;
  difficulty: Difficulty;
  domain: string;
  question_count: 5 | 10 | 15;
}

export interface RecruiterTemplateCreateResponse {
  message: string;
  template: InterviewTemplate;
}

export interface RecruiterInterviewSession {
  session_id: number;
  candidate_id: number;
  candidate_name: string;
  candidate_email: string;
  template_id: number;
  template_title: string;
  interview_type: InterviewType;
  difficulty: Difficulty;
  domain: string;
  question_count: number;
  submitted_count: number;
  status: string;
  evaluation_status: string | null;
  created_at: string;
  completed_at: string | null;
}

export interface RecruiterSessionsResponse {
  total_sessions: number;
  sessions: RecruiterInterviewSession[];
}

export const createRecruiterInterviewTemplate = async (
  data: RecruiterTemplateCreateRequest
): Promise<RecruiterTemplateCreateResponse> => {
  const response = await api.post(
    "/api/interview-templates",
    data,
    { headers: getAuthHeaders() }
  );

  return response.data;
};

export interface RecruiterInterviewTemplate extends InterviewTemplate {
  is_active: boolean;
}

export interface RecruiterTemplatesResponse {
  total_templates: number;
  templates: RecruiterInterviewTemplate[];
}

export interface RecruiterTemplateUpdateRequest
  extends RecruiterTemplateCreateRequest {
  is_active: boolean;
}

export const getMyInterviewTemplates = async (): Promise<RecruiterTemplatesResponse> => {
  const response = await api.get<RecruiterTemplatesResponse>(
    "/api/interview-templates/mine",
    { headers: getAuthHeaders() }
  );

  return response.data;
};

export const updateRecruiterInterviewTemplate = async (
  templateId: number,
  data: RecruiterTemplateUpdateRequest
): Promise<void> => {
  await api.patch(
    `/api/interview-templates/${templateId}`,
    data,
    { headers: getAuthHeaders() }
  );
};

export const deleteRecruiterInterviewTemplate = async (
  templateId: number
): Promise<void> => {
  await api.delete(
    `/api/interview-templates/${templateId}`,
    { headers: getAuthHeaders() }
  );
};

export const getRecruiterInterviewSessions =
  async (): Promise<RecruiterSessionsResponse> => {
    const response = await api.get(
      "/api/interviews/recruiter/sessions",
      { headers: getAuthHeaders() }
    );

    return response.data;
  };

export const downloadRecruiterInterviewReport = async (
  sessionId: number
): Promise<void> => {
  const response = await api.get(
    `/api/interviews/recruiter/sessions/${sessionId}/report`,
    {
      headers: getAuthHeaders(),
      responseType: "blob",
    }
  );

  const fileUrl = window.URL.createObjectURL(
    new Blob([response.data], { type: "application/pdf" })
  );

  const link = document.createElement("a");
  link.href = fileUrl;
  link.download = `SmartHire_Recruiter_Report_${sessionId}.pdf`;

  document.body.appendChild(link);
  link.click();
  link.remove();

  window.URL.revokeObjectURL(fileUrl);
};

export interface RecruiterCandidateAnalytics {
  candidate_id: number;
  candidate_name: string;
  candidate_email: string;
  interview_count: number;
  average_communication: number | null;
  average_technical_relevance: number | null;
  average_professionalism: number | null;
  average_overall: number | null;
  average_delivery_indicator: number | null;
}

export interface RecruiterPerformanceAnalytics {
  total_candidates: number;
  total_evaluated_interviews: number;
  candidates: RecruiterCandidateAnalytics[];
  recruiter_averages: {
    communication: number | null;
    technical_relevance: number | null;
    professionalism: number | null;
    overall: number | null;
    delivery_indicator: number | null;
  };
}

export const getRecruiterPerformanceAnalytics =
  async (): Promise<RecruiterPerformanceAnalytics> => {
    const response = await api.get(
      "/api/interviews/recruiter/analytics",
      { headers: getAuthHeaders() }
    );

    return response.data;
  };
