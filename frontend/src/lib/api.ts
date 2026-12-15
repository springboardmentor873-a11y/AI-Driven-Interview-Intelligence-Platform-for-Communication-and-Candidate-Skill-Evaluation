export interface User {
  id: number;
  email: string;
  full_name: string;
  role: "candidate" | "recruiter" | "admin";
  auth_provider?: string;
  email_verified?: boolean;
}

export interface EducationDetail {
  degree: string;
  institution: string;
  specialization: string;
  academic_performance: string;
  graduation_year: string;
}

export interface WorkExperience {
  company: string;
  designation: string;
  duration: string;
  responsibilities: string[];
  contributions: string[];
}

export interface ProjectItem {
  name: string;
  objective: string;
  technologies: string[];
  implementation_details: string;
  outcomes: string;
}

export interface CertificationItem {
  name: string;
  issuer: string;
}

export interface Resume {
  id: number;
  filename: string;
  parsed: {
    skills?: string[];
    domain_skills?: string[];
    technical_skills?: {
      programming_languages?: string[];
      frameworks?: string[];
      databases?: string[];
      ai_ml_technologies?: string[];
      development_tools?: string[];
      cloud_technologies?: string[];
    };
    education?: string[];
    education_details?: EducationDetail[];
    work_experience?: WorkExperience[];
    projects?: ProjectItem[];
    certifications?: CertificationItem[];
    achievements?: string[];
    core_strengths?: string[];
    interview_focus_areas?: string[];
    links?: string[];
    layout?: string;
    experience?: {
      stated_years?: number | null;
      date_range_years?: number | null;
      date_ranges?: string[];
    };
    experience_years?: number | null;
    professional_summary?: string;
    summary?: string;
    summary_source?: string;
    facts_source?: string;
    insights_source?: string;
  };
  created_at: string;
}

export interface QuestionEval {
  idx: number;
  question: string;
  question_source: string;
  answer_preview: string;
  input_mode: "typed" | "spoken";
  words: number;
  wpm: number | null;
  filler_count: number | null;
  pause_count: number | null;
  keyword_relevance: number | null;
  technical_accuracy: number | null;
  problem_solving_ability: number | null;
  evidence: string;
  improved_answer_example: string;
  evaluation_source: string;
}

export interface Evaluation {
  overall: number | null;
  rating: string;
  complete: boolean;
  coverage: number;
  categories: Record<
    string,
    {
      score: number | null;
      weight: number;
      params: Record<string, number | null>;
    }
  >;
  feedback: {
    overall_summary?: string;
    strengths?: string[];
    weaknesses?: string[];
    improvement_suggestions?: string[];
    practice_recommendations?: string[];
    action_plan?: string[];
    learning_resources?: Array<{ topic: string; suggestion: string; url?: string }>;
    criterion_status?: Record<string, string>;
    question_evaluations?: QuestionEval[];
    not_measured?: string[];
    narrative?: string | null;
    limitations?: string;
    llm_available?: boolean;
    parameter_coverage?: number;
    measured_count?: number;
    total_count?: number;
    provisional_note?: string;
  };
}

export interface Interview {
  id: number;
  type: "technical" | "hr" | "behavioral" | "aptitude";
  domain: string;
  difficulty: "easy" | "medium" | "hard";
  current_difficulty: "easy" | "medium" | "hard";
  status: "created" | "in_progress" | "completed";
  num_questions: number;
  duration_limit_seconds: number;
  scheduled_at: string | null;
  consent: {
    given: boolean;
    recording: boolean;
    behavioral: boolean;
    shared: boolean;
  };
  started_at: string | null;
  completed_at: string | null;
  question_sources: string[];
  evaluation?: Evaluation;
}

const TOKEN_KEY = "smarthire_token";
const REFRESH_KEY = "smarthire_refresh_token";

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function setToken(token: string | null) {
  if (token) localStorage.setItem(TOKEN_KEY, token);
  else localStorage.removeItem(TOKEN_KEY);
}

export function getRefreshToken(): string | null {
  return localStorage.getItem(REFRESH_KEY);
}

export function setRefreshToken(token: string | null) {
  if (token) localStorage.setItem(REFRESH_KEY, token);
  else localStorage.removeItem(REFRESH_KEY);
}

let refreshInFlight: Promise<string | null> | null = null;

async function tryRefreshAccessToken(): Promise<string | null> {
  const rt = getRefreshToken();
  if (!rt) return null;
  if (!refreshInFlight) {
    refreshInFlight = fetch("/api/auth/refresh", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ refresh_token: rt }),
    })
      .then(async (res) => {
        if (!res.ok) {
          setToken(null);
          setRefreshToken(null);
          return null;
        }
        const data = (await res.json()) as { access_token: string; refresh_token: string };
        setToken(data.access_token);
        setRefreshToken(data.refresh_token);
        return data.access_token;
      })
      .catch(() => null)
      .finally(() => {
        refreshInFlight = null;
      });
  }
  return refreshInFlight;
}

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

export async function api<T = unknown>(
  path: string,
  options: RequestInit = {},
  _retried = false
): Promise<T> {
  const headers = new Headers(options.headers);
  const token = getToken();
  if (token && !headers.has("Authorization")) {
    headers.set("Authorization", `Bearer ${token}`);
  }
  if (
    options.body &&
    !(options.body instanceof FormData) &&
    !(options.body instanceof URLSearchParams) &&
    !headers.has("Content-Type")
  ) {
    headers.set("Content-Type", "application/json");
  }

  const res = await fetch(path, { ...options, headers });
  if (
    res.status === 401 &&
    !_retried &&
    !path.startsWith("/api/auth/login") &&
    !path.startsWith("/api/auth/refresh")
  ) {
    const newTok = await tryRefreshAccessToken();
    if (newTok) {
      headers.set("Authorization", `Bearer ${newTok}`);
      return api<T>(path, { ...options, headers }, true);
    }
  }
  if (res.status === 204) return undefined as T;

  const contentType = res.headers.get("content-type") || "";
  const data = contentType.includes("application/json")
    ? await res.json().catch(() => null)
    : await res.text().catch(() => null);

  if (!res.ok) {
    const detail =
      (data && typeof data === "object" && "detail" in data && String((data as { detail: unknown }).detail)) ||
      (typeof data === "string" && data) ||
      `Request failed (${res.status})`;
    throw new ApiError(res.status, detail);
  }
  return data as T;
}

export async function downloadPdf(path: string, filename: string) {
  const token = getToken();
  const res = await fetch(path, {
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  });
  if (!res.ok) {
    throw new ApiError(res.status, "Failed to download PDF report");
  }
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}
