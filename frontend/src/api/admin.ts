
import API from "./auth";

// --------------------------------------------------
// USER TYPES
// --------------------------------------------------

export interface AdminUser {
  id: number;
  full_name: string;
  email: string;
  role: "candidate" | "recruiter" | "admin";
  is_active: boolean;
  created_at: string;
}

export interface UserStats {
  total_users: number;
  total_candidates: number;
  total_recruiters: number;
  active_users: number;
  inactive_users: number;
}

// --------------------------------------------------
// USER APIs
// --------------------------------------------------

export const getAllUsers = async (): Promise<AdminUser[]> => {
  const token = localStorage.getItem("access_token");

  if (!token) throw new Error("Please login first");

  const response = await API.get("/api/admin/users/", {
    headers: { Authorization: `Bearer ${token}` },
  });

  return response.data;
};

export const getUserStats = async (): Promise<UserStats> => {
  const token = localStorage.getItem("access_token");

  if (!token) throw new Error("Please login first");

  const response = await API.get("/api/admin/users/stats", {
    headers: { Authorization: `Bearer ${token}` },
  });

  return response.data;
};

export const searchUsers = async (
  search?: string,
  role?: string,
  is_active?: boolean
): Promise<AdminUser[]> => {
  const token = localStorage.getItem("access_token");

  if (!token) throw new Error("Please login first");

  const response = await API.get("/api/admin/users/search", {
    params: {
      search: search || undefined,
      role: role || undefined,
      is_active,
    },
    headers: { Authorization: `Bearer ${token}` },
  });

  return response.data;
};

export const updateUserStatus = async (
  userId: number,
  is_active: boolean
): Promise<AdminUser> => {
  const token = localStorage.getItem("access_token");

  if (!token) throw new Error("Please login first");

  const response = await API.patch(
    `/api/admin/users/${userId}/status`,
    { is_active },
    {
      headers: { Authorization: `Bearer ${token}` },
    }
  );

  return response.data;
};

export const getUserById = async (
  userId: number
): Promise<AdminUser> => {
  const token = localStorage.getItem("access_token");

  if (!token) throw new Error("Please login first");

  const response = await API.get(`/api/admin/users/${userId}`, {
    headers: { Authorization: `Bearer ${token}` },
  });

  return response.data;
};

// --------------------------------------------------
// RECRUITER OVERVIEW
// --------------------------------------------------

export interface RecruiterOverview {
  recruiter_id: number;
  full_name: string;
  email: string;
  is_active: boolean;
  created_at: string;
  total_jobs: number;
  active_jobs: number;
  total_applications: number;
  pending_applications: number;
  accepted_applications: number;
  rejected_applications: number;
}

export const getRecruiterOverview = async (): Promise<RecruiterOverview[]> => {
  const token = localStorage.getItem("access_token");

  if (!token) throw new Error("Please login first");

  const response = await API.get("/api/admin/recruiters/overview", {
    headers: { Authorization: `Bearer ${token}` },
  });

  return response.data;
};

// --------------------------------------------------
// LOGIN SESSIONS
// --------------------------------------------------

export interface LoginSession {
  session_id: number;
  user_id: number;
  full_name: string;
  email: string;
  role: "candidate" | "recruiter" | "admin";
  login_time: string;
  expires_at: string;
}

export interface LoginSessionResponse {
  total_sessions: number;
  active_sessions: number;
  sessions: LoginSession[];
}

export const getLoginSessions = async (
  limit: number = 50,
  offset: number = 0
): Promise<LoginSessionResponse> => {
  const token = localStorage.getItem("access_token");

  if (!token) throw new Error("Please login first");

  const response = await API.get(
    "/api/admin/activity/login-sessions",
    {
      params: { limit, offset },
      headers: { Authorization: `Bearer ${token}` },
    }
  );

  return response.data;
};

// --------------------------------------------------
// PLATFORM ACTIVITY OVERVIEW
// --------------------------------------------------

export interface ActivityOverview {
  total_login_sessions: number;
  total_interviews: number;
  total_jobs: number;
  total_applications: number;
}

export const getActivityOverview = async (): Promise<ActivityOverview> => {
  const token = localStorage.getItem("access_token");

  if (!token) throw new Error("Please login first");

  const response = await API.get(
    "/api/admin/activity/overview",
    {
      headers: { Authorization: `Bearer ${token}` },
    }
  );

  return response.data;
};

// --------------------------------------------------
// RECENT PLATFORM ACTIVITIES
// --------------------------------------------------

export type ActivityType =
  | "Login"
  | "Interview"
  | "Job Posted"
  | "Application";

export interface RecentActivity {
  activity_id: string;
  activity_type: ActivityType;
  user_id: number;
  full_name: string;
  email: string;
  role: "candidate" | "recruiter" | "admin";
  details: string;
  status: string;
  activity_time: string | null;
}

export interface RecentActivityResponse {
  total_activities: number;
  limit: number;
  offset: number;
  activities: RecentActivity[];
}

export const getRecentActivities = async (
  limit: number = 50,
  offset: number = 0
): Promise<RecentActivityResponse> => {
  const token = localStorage.getItem("access_token");

  if (!token) throw new Error("Please login first");

  const response = await API.get(
    "/api/admin/activity/recent-activities",
    {
      params: { limit, offset },
      headers: { Authorization: `Bearer ${token}` },
    }
  );

  return response.data;
};

// --------------------------------------------------
// PLATFORM ANALYTICS TYPES
// --------------------------------------------------

export interface AnalyticsDistribution {
  name: string;
  value: number;
}

export interface PlatformAnalyticsOverview {
  total_users: number;
  total_candidates: number;
  total_recruiters: number;
  total_admins: number;
  active_users: number;
  inactive_users: number;
  total_jobs: number;
  total_applications: number;
  total_interviews: number;
  total_login_sessions: number;
  unexpired_sessions: number;
}

export interface JobAnalytics {
  status_distribution: AnalyticsDistribution[];
  employment_type_distribution: AnalyticsDistribution[];
}

export interface ApplicationAnalytics {
  status_distribution: AnalyticsDistribution[];
}

export interface InterviewAnalytics {
  status_distribution: AnalyticsDistribution[];
  type_distribution: AnalyticsDistribution[];
  difficulty_distribution: AnalyticsDistribution[];
}

export interface PlatformTrend {
  date: string;
  users: number;
  jobs: number;
  applications: number;
  interviews: number;
}

export interface PlatformAnalyticsResponse {
  date_range: {
    start_date: string | null;
    end_date: string | null;
  };
  overview: PlatformAnalyticsOverview;
  user_distribution: AnalyticsDistribution[];
  job_analytics: JobAnalytics;
  application_analytics: ApplicationAnalytics;
  interview_analytics: InterviewAnalytics;
  platform_trends: PlatformTrend[];
}

// --------------------------------------------------
// PLATFORM ANALYTICS API
// --------------------------------------------------

export const getPlatformAnalytics = async (
  startDate?: string,
  endDate?: string
): Promise<PlatformAnalyticsResponse> => {
  const token = localStorage.getItem("access_token");

  if (!token) throw new Error("Please login first");

  const response = await API.get(
    "/api/admin/analytics/overview",
    {
      params: {
        start_date: startDate || undefined,
        end_date: endDate || undefined,
      },
      headers: { Authorization: `Bearer ${token}` },
    }
  );

  return response.data;
};
