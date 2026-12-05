
import api from "./api";

export type AdminUserRole =
  | "job_seeker"
  | "recruiter"
  | "admin";

export interface AdminUser {
  id: number;
  full_name: string;
  email: string;
  role: AdminUserRole;
  is_verified: boolean;
  is_active: boolean;
  created_at: string | null;
}

export interface AdminActivity {
  id: number;
  user_id: number | null;
  user_name: string | null;
  user_email: string | null;
  action: string;
  details: string | null;
  created_at: string;
}

export interface AdminPlatformAnalytics {
  total_users: number;
  total_candidates: number;
  total_recruiters: number;
  total_admins: number;
  total_resumes: number;
  total_interviews: number;
  completed_interviews: number;
  active_interviews: number;
  total_evaluations: number;
  average_overall_score: number | null;
  average_communication_score: number | null;
  average_technical_score: number | null;
  average_professionalism_score: number | null;
}

export interface AdminPlatformSettings {
  id: number;
  max_resume_size_mb: number;
  allowed_resume_extensions: string[];
  updated_by: number | null;
  updated_at: string | null;
}

export interface AdminPlatformSettingsUpdate {
  max_resume_size_mb: number;
  allowed_resume_extensions: string[];
}

export interface AdminAIConfiguration {
  ai_resume_extraction_enabled: boolean;
  provider: string;
  model: string;
  api_key_configured: boolean;
}

export interface AdminAIConfigurationUpdate {
  ai_resume_extraction_enabled: boolean;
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

export const getAdminUsers = async (
  role?: AdminUserRole
): Promise<AdminUser[]> => {
  const response = await api.get("/api/admin/users", {
    headers: getAuthHeaders(),
    params: role ? { role } : {},
  });

  return response.data;
};

export const updateAdminUserStatus = async (
  userId: number,
  isActive: boolean
): Promise<AdminUser> => {
  const response = await api.patch(
    `/api/admin/users/${userId}/status`,
    { is_active: isActive },
    { headers: getAuthHeaders() }
  );

  return response.data;
};

export const getAdminActivities = async (
  limit: number = 100
): Promise<AdminActivity[]> => {
  const response = await api.get("/api/admin/activities", {
    headers: getAuthHeaders(),
    params: { limit },
  });

  return response.data;
};

export const getAdminAnalytics =
  async (): Promise<AdminPlatformAnalytics> => {
    const response = await api.get("/api/admin/analytics", {
      headers: getAuthHeaders(),
    });

    return response.data;
  };

// Platform Settings

export const getAdminPlatformSettings =
  async (): Promise<AdminPlatformSettings> => {
    const response = await api.get("/api/admin/settings", {
      headers: getAuthHeaders(),
    });

    return response.data;
  };

export const updateAdminPlatformSettings = async (
  data: AdminPlatformSettingsUpdate
): Promise<AdminPlatformSettings> => {
  const response = await api.put(
    "/api/admin/settings",
    data,
    { headers: getAuthHeaders() }
  );

  return response.data;
};

// AI Configuration

export const getAdminAIConfiguration =
  async (): Promise<AdminAIConfiguration> => {
    const response = await api.get("/api/admin/ai-config", {
      headers: getAuthHeaders(),
    });

    return response.data;
  };

export const updateAdminAIConfiguration = async (
  data: AdminAIConfigurationUpdate
): Promise<AdminAIConfiguration> => {
  const response = await api.put(
    "/api/admin/ai-config",
    data,
    { headers: getAuthHeaders() }
  );

  return response.data;
};

// Recruiter-Candidate Assignments

export interface RecruiterAssignment {
  id: number;
  recruiter_id: number;
  candidate_id: number;
  assigned_by: number | null;
  created_at: string;
}

export interface RecruiterAssignmentCreate {
  recruiter_id: number;
  candidate_id: number;
}

export const getRecruiterAssignments = async (): Promise<RecruiterAssignment[]> => {
  const response = await api.get("/api/admin/assignments", {
    headers: getAuthHeaders(),
  });

  return response.data;
};

export const createRecruiterAssignment = async (
  data: RecruiterAssignmentCreate
): Promise<RecruiterAssignment> => {
  const response = await api.post(
    "/api/admin/assignments",
    data,
    { headers: getAuthHeaders() }
  );

  return response.data;
};

export const deleteRecruiterAssignment = async (
  assignmentId: number
): Promise<{ message: string }> => {
  const response = await api.delete(
    `/api/admin/assignments/${assignmentId}`,
    { headers: getAuthHeaders() }
  );

  return response.data;
};
