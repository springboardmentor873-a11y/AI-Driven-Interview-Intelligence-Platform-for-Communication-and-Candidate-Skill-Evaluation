
import { useEffect, useState } from "react";
import {
  ArrowLeft,
  FileText,
  Mail,
  Calendar,
  BriefcaseBusiness,
  Clock,
  CheckCircle,
  XCircle,
  Loader2,
  AlertCircle,
  RefreshCw,
} from "lucide-react";
import { useNavigate } from "react-router-dom";
import {
  getRecruiterApplications,
  updateApplicationStatus,
  type RecruiterApplication,
  type ApplicationStatus,
} from "../../api/jobs";

function RecruiterApplications() {
  const navigate = useNavigate();

  const [applications, setApplications] = useState<RecruiterApplication[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [updatingId, setUpdatingId] = useState<number | null>(null);
  const [successMessage, setSuccessMessage] = useState("");

  const fetchApplications = async () => {
    try {
      setLoading(true);
      setError("");
      const data = await getRecruiterApplications();
      setApplications(data);
    } catch (err: any) {
      setError(
        err.response?.data?.detail ||
        "Unable to load applications. Please try again."
      );
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchApplications();
  }, []);

  const handleStatusChange = async (
    applicationId: number,
    status: ApplicationStatus
  ) => {
    try {
      setUpdatingId(applicationId);
      setError("");
      setSuccessMessage("");

      await updateApplicationStatus(applicationId, status);

      setApplications((previous) =>
        previous.map((application) =>
          application.id === applicationId
            ? { ...application, status }
            : application
        )
      );

      setSuccessMessage("Application status updated successfully.");
    } catch (err: any) {
      setError(
        err.response?.data?.detail ||
        "Unable to update application status."
      );
    } finally {
      setUpdatingId(null);
    }
  };

  const getStatusStyle = (status: ApplicationStatus) => {
    switch (status) {
      case "shortlisted":
        return {
          label: "Shortlisted",
          className: "bg-green-100 text-green-700",
          icon: <CheckCircle size={15} />,
        };
      case "rejected":
        return {
          label: "Rejected",
          className: "bg-red-100 text-red-700",
          icon: <XCircle size={15} />,
        };
      default:
        return {
          label: "Pending",
          className: "bg-yellow-100 text-yellow-700",
          icon: <Clock size={15} />,
        };
    }
  };

  const pendingCount = applications.filter(
    (application) => application.status === "pending"
  ).length;

  const shortlistedCount = applications.filter(
    (application) => application.status === "shortlisted"
  ).length;

  const rejectedCount = applications.filter(
    (application) => application.status === "rejected"
  ).length;

  return (
    <div className="min-h-screen bg-[#F8FAFC]">
      <header className="bg-[#172554] text-white px-5 sm:px-8 py-5 flex justify-between items-center">
        <h1 className="text-xl font-bold">
          SmartHire <span className="text-teal-400">AI</span>
        </h1>

        <button
          onClick={() => navigate("/recruiter/dashboard")}
          className="text-sm text-gray-200 hover:text-white"
        >
          Dashboard
        </button>
      </header>

      <main className="max-w-6xl mx-auto p-4 sm:p-8">
        <button
          onClick={() => navigate("/recruiter/dashboard")}
          className="inline-flex items-center gap-2 text-sm text-teal-700 hover:text-teal-900 font-semibold mb-6"
        >
          <ArrowLeft size={17} />
          Back to Dashboard
        </button>

        <div className="flex flex-wrap justify-between items-center gap-4 mb-8">
          <div>
            <h2 className="text-2xl font-bold text-[#172554]">
              Candidate Applications
            </h2>
            <p className="text-gray-500 mt-2">
              Review candidates who have applied for your job postings.
            </p>
          </div>

          <button
            onClick={fetchApplications}
            disabled={loading}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg border border-gray-200 bg-white text-gray-700 hover:bg-gray-50 disabled:opacity-50"
          >
            <RefreshCw size={16} className={loading ? "animate-spin" : ""} />
            Refresh
          </button>
        </div>

        {/* Statistics */}
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 mb-8">
          <div className="bg-white rounded-xl border border-gray-100 shadow-sm p-5">
            <p className="text-sm text-gray-500">Total Applications</p>
            <h3 className="text-3xl font-bold text-[#172554] mt-2">
              {loading ? "..." : applications.length}
            </h3>
          </div>

          <div className="bg-white rounded-xl border border-gray-100 shadow-sm p-5">
            <p className="text-sm text-gray-500">Pending</p>
            <h3 className="text-3xl font-bold text-yellow-600 mt-2">
              {loading ? "..." : pendingCount}
            </h3>
          </div>

          <div className="bg-white rounded-xl border border-gray-100 shadow-sm p-5">
            <p className="text-sm text-gray-500">Shortlisted</p>
            <h3 className="text-3xl font-bold text-green-600 mt-2">
              {loading ? "..." : shortlistedCount}
            </h3>
          </div>

          <div className="bg-white rounded-xl border border-gray-100 shadow-sm p-5">
            <p className="text-sm text-gray-500">Rejected</p>
            <h3 className="text-3xl font-bold text-red-600 mt-2">
              {loading ? "..." : rejectedCount}
            </h3>
          </div>
        </div>

        {successMessage && (
          <div className="mb-5 p-4 rounded-lg bg-green-50 text-green-700 flex items-center gap-2">
            <CheckCircle size={18} />
            {successMessage}
          </div>
        )}

        {error && (
          <div className="mb-5 p-4 rounded-lg bg-red-50 text-red-700 flex items-center gap-2">
            <AlertCircle size={18} />
            {error}
          </div>
        )}

        {/* Applications List */}
        {loading ? (
          <div className="bg-white rounded-xl border border-gray-100 p-12 text-center">
            <Loader2 size={30} className="animate-spin text-teal-700 mx-auto" />
            <p className="text-gray-500 mt-3">Loading applications...</p>
          </div>
        ) : applications.length === 0 ? (
          <div className="bg-white rounded-xl border border-gray-100 p-12 text-center">
            <BriefcaseBusiness size={40} className="text-teal-700 mx-auto" />
            <h3 className="font-semibold text-[#172554] mt-4">
              No Applications Yet
            </h3>
            <p className="text-sm text-gray-500 mt-2">
              Applications submitted by candidates will appear here.
            </p>
          </div>
        ) : (
          <div className="space-y-5">
            {applications.map((application) => {
              const status = getStatusStyle(application.status);

              return (
                <div
                  key={application.id}
                  className="bg-white rounded-xl border border-gray-100 shadow-sm p-5 sm:p-6"
                >
                  <div className="flex flex-col sm:flex-row sm:justify-between gap-4">
                    <div className="min-w-0">
                      <h3 className="text-lg font-bold text-[#172554]">
                        {application.candidate_name}
                      </h3>

                      <p className="text-sm text-gray-500 mt-1 flex items-center gap-2 break-all">
                        <Mail size={15} />
                        {application.candidate_email}
                      </p>

                      <p className="text-sm text-gray-600 mt-3 flex items-center gap-2">
                        <BriefcaseBusiness size={16} className="text-teal-700" />
                        {application.job_title}
                      </p>

                      <p className="text-xs text-gray-400 mt-2 flex items-center gap-2">
                        <Calendar size={14} />
                        Applied on:{" "}
                        {new Date(application.applied_at).toLocaleDateString(
                          "en-IN",
                          {
                            day: "2-digit",
                            month: "short",
                            year: "numeric",
                          }
                        )}
                      </p>
                    </div>

                    <div className="flex flex-col items-start sm:items-end gap-3">
                      <span
                        className={`inline-flex items-center gap-2 px-3 py-1.5 rounded-full text-xs font-semibold ${status.className}`}
                      >
                        {status.icon}
                        {status.label}
                      </span>

                      <select
                        value={application.status}
                        disabled={updatingId === application.id}
                        onChange={(event) =>
                          handleStatusChange(
                            application.id,
                            event.target.value as ApplicationStatus
                          )
                        }
                        className="border border-gray-200 rounded-lg px-3 py-2 text-sm text-gray-700 bg-white focus:outline-none focus:ring-2 focus:ring-teal-500 disabled:opacity-50"
                      >
                        <option value="pending">Pending</option>
                        <option value="shortlisted">Shortlisted</option>
                        <option value="rejected">Rejected</option>
                      </select>

                      {updatingId === application.id && (
                        <span className="text-xs text-teal-700 flex items-center gap-1">
                          <Loader2 size={13} className="animate-spin" />
                          Updating...
                        </span>
                      )}
                    </div>
                  </div>

                  <div className="mt-5 pt-5 border-t border-gray-100">
                    <h4 className="text-sm font-semibold text-[#172554] flex items-center gap-2">
                      <FileText size={17} />
                      Cover Letter
                    </h4>

                    <p className="text-sm text-gray-600 mt-2 whitespace-pre-wrap break-words">
                      {application.cover_letter?.trim() ||
                        "No cover letter provided."}
                    </p>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </main>
    </div>
  );
}

export default RecruiterApplications;
