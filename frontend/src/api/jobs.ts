
import API from "./auth";

// Job Type
export interface Job {
  id: number;
  recruiter_id: number;
  title: string;
  description: string;
  location: string;
  employment_type: "Full-time" | "Part-time" | "Internship" | "Contract";
  experience_required: string | null;
  salary_min: number | null;
  salary_max: number | null;
  skills_required: string | null;
  status: "active" | "closed";
  posted_at: string;
  updated_at: string | null;
}

// Create Job Request
export interface JobCreateData {
  title: string;
  description: string;
  location: string;
  employment_type: "Full-time" | "Part-time" | "Internship" | "Contract";
  experience_required?: string | null;
  salary_min?: number | null;
  salary_max?: number | null;
  skills_required?: string | null;
}

// Update Job Request
export type JobUpdateData = Partial<JobCreateData> & {
  status?: "active" | "closed";
};

// Get JWT Token
const getAuthHeaders = () => {
  const token = localStorage.getItem("access_token");

  if (!token) {
    throw new Error("Please login first");
  }

  return {
    Authorization: `Bearer ${token}`,
  };
};

// Create Job API
export const createJob = async (
  jobData: JobCreateData
): Promise<Job> => {
  const response = await API.post(
    "/api/jobs/",
    jobData,
    {
      headers: getAuthHeaders(),
    }
  );

  return response.data;
};

// Get My Jobs API
export const getMyJobs = async (): Promise<Job[]> => {
  const response = await API.get(
    "/api/jobs/my-jobs",
    {
      headers: getAuthHeaders(),
    }
  );

  return response.data;
};

// Update Job API
export const updateJob = async (
  jobId: number,
  jobData: JobUpdateData
): Promise<Job> => {
  const response = await API.put(
    `/api/jobs/${jobId}`,
    jobData,
    {
      headers: getAuthHeaders(),
    }
  );

  return response.data;
};

// Delete Job API
export const deleteJob = async (
  jobId: number
) => {
  const response = await API.delete(
    `/api/jobs/${jobId}`,
    {
      headers: getAuthHeaders(),
    }
  );

  return response.data;
};


// Application Types

export type ApplicationStatus =
  | "pending"
  | "shortlisted"
  | "rejected";

export interface ApplicationCreateData {
  cover_letter?: string | null;
}

export interface CandidateApplication {
  id: number;
  job_id: number;
  candidate_id: number;
  cover_letter: string | null;
  status: ApplicationStatus;
  applied_at: string;
  updated_at: string | null;
  job_title: string;
  company_location: string;
  employment_type: string;
}

// Apply for a Job API
export const applyForJob = async (
  jobId: number,
  applicationData: ApplicationCreateData
) => {
  const response = await API.post(
    `/api/applications/${jobId}`,
    applicationData,
    {
      headers: getAuthHeaders(),
    }
  );

  return response.data;
};

// Get Candidate's Applications API
export const getMyApplications = async (): Promise<
  CandidateApplication[]
> => {
  const response = await API.get(
    "/api/applications/my-applications",
    {
      headers: getAuthHeaders(),
    }
  );

  return response.data;
};


// Recruiter Application Types
export interface RecruiterApplication {
  id: number;
  job_id: number;
  candidate_id: number;
  cover_letter: string | null;
  status: ApplicationStatus;
  applied_at: string;
  updated_at: string | null;
  candidate_name: string;
  candidate_email: string;
  job_title: string;
}

// Get Applications Received by Recruiter
export const getRecruiterApplications = async (): Promise<
  RecruiterApplication[]
> => {
  const response = await API.get(
    "/api/applications/recruiter",
    { headers: getAuthHeaders() }
  );

  return response.data;
};

// Update Application Status
export const updateApplicationStatus = async (
  applicationId: number,
  status: ApplicationStatus
) => {
  const response = await API.patch(
    `/api/applications/${applicationId}/status`,
    { status },
    { headers: getAuthHeaders() }
  );

  return response.data;
};