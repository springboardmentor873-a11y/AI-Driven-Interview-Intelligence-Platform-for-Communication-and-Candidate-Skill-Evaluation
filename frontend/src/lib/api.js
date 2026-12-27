import axios from "axios";

export const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL ||
  (import.meta.env.PROD ? "/api/v1" : "http://localhost:8000/api/v1");

export const api = axios.create({
  baseURL: API_BASE_URL,
  timeout: 15000,
  withCredentials: true,
  headers: { "Content-Type": "application/json" },
});

api.interceptors.request.use((config) => {
  const token = localStorage.getItem("smarthire_access_token");
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

// Auto-refresh token on 401 responses
let isRefreshing = false;
let failedQueue = [];

const processQueue = (error, token = null) => {
  failedQueue.forEach((prom) => {
    if (error) {
      prom.reject(error);
    } else {
      prom.resolve(token);
    }
  });
  failedQueue = [];
};

api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const originalRequest = error.config;

    // Handle token refresh if unauthorized and not already retrying
    if (
      error.response?.status === 401 &&
      !originalRequest._retry &&
      !originalRequest.url?.includes("/auth/")
    ) {
      if (isRefreshing) {
        return new Promise((resolve, reject) => {
          failedQueue.push({ resolve, reject });
        })
          .then((token) => {
            originalRequest.headers.Authorization = `Bearer ${token}`;
            return api(originalRequest);
          })
          .catch((err) => Promise.reject(err));
      }

      originalRequest._retry = true;
      isRefreshing = true;

      try {
        const { data } = await axios.post(
          `${API_BASE_URL}/auth/refresh`,
          {},
          { withCredentials: true, timeout: 15000 }
        );
        const newToken = data.access_token;
        localStorage.setItem("smarthire_access_token", newToken);
        api.defaults.headers.common.Authorization = `Bearer ${newToken}`;
        processQueue(null, newToken);
        originalRequest.headers.Authorization = `Bearer ${newToken}`;
        return api(originalRequest);
      } catch (refreshErr) {
        processQueue(refreshErr, null);
        localStorage.removeItem("smarthire_access_token");
        localStorage.removeItem("smarthire_user");
        return Promise.reject(refreshErr);
      } finally {
        isRefreshing = false;
      }
    }

    const isGoogleAuthRequest = originalRequest?.url?.includes("/auth/google");
    const isTimeout =
      error?.code === "ECONNABORTED" ||
      (typeof error?.message === "string" && error.message.toLowerCase().includes("timeout"));

    const message =
      error?.response?.data?.error?.message ||
      error?.response?.data?.detail ||
      error?.response?.data?.message ||
      (error?.response?.status === 404
        ? "The requested information could not be found."
        : error?.response?.status === 401
          ? isGoogleAuthRequest
            ? "Google Sign-In could not be verified. Please try again or use your email and password."
            : "Invalid email or password."
          : error?.response?.status === 503 && isGoogleAuthRequest
            ? "Google Sign-In is temporarily unavailable. Please try again shortly or sign in with your email and password."
            : error?.response?.status === 403
              ? "You do not have permission to access this resource."
              : isTimeout
                ? "The request timed out while waiting for assessment processing. Your saved progress is safe—please retry or check Interview History."
                : !error?.response
                  ? "Unable to connect to the service. Please check your network connection and try again."
                  : error.message || "Request failed. Please try again.");

    return Promise.reject(
      new Error(typeof message === "string" ? message : "Request failed.")
    );
  }
);

// Auth endpoints
export const authApi = {
  login: (data) => api.post("/auth/login", data),
  register: (data) => api.post("/auth/register", data),
  googleAuth: (credential, invite_code) =>
    api.post("/auth/google", invite_code ? { credential, invite_code } : { credential }),
  linkGoogleAccount: ({ credential, current_password }) =>
    api.post(
      "/auth/google/link",
      current_password ? { credential, current_password } : { credential }
    ),
  refresh: () => api.post("/auth/refresh"),
  logout: () => api.post("/auth/logout"),
  logoutAll: () => api.post("/auth/logout-all"),
  changePassword: (data) => api.post("/auth/password/change", data),
  forgotPassword: (email) => api.post("/auth/password/forgot", { email }),
  resetPassword: (data) => api.post("/auth/password/reset", data),
  getMe: () => api.get("/users/me"),
  getPublicConfig: () => api.get("/config/public"),
};

// Candidate endpoints
export const candidateApi = {
  getStats: () => api.get("/candidate/stats"),
  getAnalytics: (params = {}) => api.get("/candidate/analytics", { params }),
  requestRecruiterApproval: () => api.post("/candidate/recruiter-request"),
  getInterviews: (limit = 50, offset = 0, status = "") =>
    api.get(`/candidate/interviews?limit=${limit}&offset=${offset}${status ? `&status=${status}` : ""}`),
  getInterview: (id) => api.get(`/candidate/interviews/${id}`),
  generateInterview: (data) =>
    api.post("/candidate/interviews/generate", data, { timeout: 60000 }),
  saveAnswer: (interviewId, data) =>
    api.post(`/candidate/interviews/${interviewId}/answers`, data),
  submitInterview: (interviewId, data) =>
    api.post(`/candidate/interviews/${interviewId}/submit`, data, { timeout: 120000 }),
  evaluateInterview: (interviewId) =>
    api.post(`/candidate/interviews/${interviewId}/evaluate`, {}, { timeout: 120000 }),
  getInterviewEvaluation: (interviewId) =>
    api.get(`/candidate/interviews/${interviewId}/evaluation`),
  downloadInterviewReportPdf: (interviewId) =>
    api.get(`/candidate/interviews/${interviewId}/report/pdf`, {
      responseType: "blob",
      timeout: 60000,
    }),
  updateMonitoringConsent: (interviewId, consented) =>
    api.post(`/candidate/interviews/${interviewId}/consent`, { consented }),
  uploadQuestionAudio: (interviewId, { questionIndex, durationSeconds, file, filename = "answer.webm", signal }) => {
    const formData = new FormData();
    formData.append("question_index", String(questionIndex));
    formData.append("duration_seconds", String(durationSeconds));
    formData.append("file", file, filename);
    return api.post(`/candidate/interviews/${interviewId}/audio`, formData, {
      headers: { "Content-Type": "multipart/form-data" },
      timeout: 60000,
      signal,
    });
  },
  analyzeVideoFrame: (interviewId, { file, signal }) => {
    const formData = new FormData();
    formData.append("file", file, "frame.jpg");
    return api.post(`/candidate/interviews/${interviewId}/video-frames`, formData, {
      headers: { "Content-Type": "multipart/form-data" },
      timeout: 15000,
      signal,
    });
  },
  createInterview: (data) => api.post("/candidate/interviews", data),
  getResumes: () => api.get("/candidate/resumes"),
  getResume: (id) => api.get(`/candidate/resumes/${id}`),
  getResumeParsed: (id) => api.get(`/candidate/resumes/${id}/parsed`),
  getResumeAnalysis: (id) =>
    api.get(`/candidate/resumes/${id}/analysis`, { timeout: 60000 }),
  getResumeFileUrl: (id) => `${API_BASE_URL}/candidate/resumes/${id}/file`,
  downloadResumeFile: (id) =>
    api.get(`/candidate/resumes/${id}/file`, {
      responseType: "blob",
      timeout: 60000,
    }),
  uploadResumeFile: (file) => {
    const formData = new FormData();
    formData.append("file", file);
    return api.post("/candidate/resumes/upload", formData, {
      headers: { "Content-Type": "multipart/form-data" },
      timeout: 60000,
    });
  },
  uploadResume: (data) => api.post("/candidate/resumes", data),
  deleteResume: (id) => api.delete(`/candidate/resumes/${id}`),
};

// Recruiter endpoints
export const recruiterApi = {
  getStats: () => api.get("/recruiter/stats"),
  getAnalytics: (params = {}) => api.get("/recruiter/analytics", { params }),
  getCandidates: (params = {}) => api.get("/recruiter/candidates", { params }),
  getCandidate: (id) => api.get(`/recruiter/candidates/${id}`),
  downloadCandidateInterviewReportPdf: (candidateId, interviewId) =>
    api.get(`/recruiter/candidates/${candidateId}/interviews/${interviewId}/report/pdf`, {
      responseType: "blob",
      timeout: 60000,
    }),
};

// Notifications & scheduled interview reminders
export const notificationApi = {
  list: (params = {}) => api.get("/notifications", { params }),
  markRead: (id) => api.post(`/notifications/${id}/read`),
  markAllRead: () => api.post("/notifications/read-all"),
};

export const reminderApi = {
  list: (status = "") => api.get("/reminders", { params: status ? { status } : {} }),
  create: (data) => api.post("/reminders", data),
  update: (id, data) => api.patch(`/reminders/${id}`, data),
  cancel: (id) => api.post(`/reminders/${id}/cancel`),
  remove: (id) => api.delete(`/reminders/${id}`),
};

// Admin endpoints
export const adminApi = {
  getStats: () => api.get("/admin/stats"),
  getAnalytics: (params = {}) => api.get("/admin/analytics", { params }),
  getUsers: (params = {}) => api.get("/admin/users", { params }),
  getUser: (id) => api.get(`/admin/users/${id}`),
  grantRole: (userId, role) =>
    api.post(`/admin/users/${userId}/roles`, { role }),
  revokeRole: (userId, role) =>
    api.delete(`/admin/users/${userId}/roles/${role}`),
  dismissRecruiterRequest: (userId) =>
    api.post(`/admin/users/${userId}/recruiter-request/dismiss`),
  updateStatus: (userId, status) =>
    api.patch(`/admin/users/${userId}/status`, { status }),
  deleteUser: (userId) => api.delete(`/admin/users/${userId}`),
};
