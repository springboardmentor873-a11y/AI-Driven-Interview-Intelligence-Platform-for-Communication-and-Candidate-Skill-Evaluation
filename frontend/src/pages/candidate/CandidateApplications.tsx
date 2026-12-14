
import { useEffect, useState } from "react";
import {
  ArrowLeft,
  BriefcaseBusiness,
  MapPin,
  Calendar,
  FileText,
  Clock,
  CheckCircle,
  XCircle,
  Loader2,
  AlertCircle,
} from "lucide-react";
import { useNavigate } from "react-router-dom";
import {
  getMyApplications,
  type CandidateApplication,
} from "../../api/jobs";

function CandidateApplications() {
  const navigate = useNavigate();

  const [applications, setApplications] = useState<CandidateApplication[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    const fetchApplications = async () => {
      try {
        setLoading(true);
        setError("");

        const data = await getMyApplications();
        setApplications(data);
      } catch (err: any) {
        setError(
          err.response?.data?.detail ||
          "Unable to load your applications."
        );
      } finally {
        setLoading(false);
      }
    };

    fetchApplications();
  }, []);

  const getStatusStyle = (status: string) => {
    switch (status) {
      case "shortlisted":
        return {
          label: "Shortlisted",
          className: "bg-green-100 text-green-700",
          icon: <CheckCircle size={16} />,
        };

      case "rejected":
        return {
          label: "Rejected",
          className: "bg-red-100 text-red-700",
          icon: <XCircle size={16} />,
        };

      default:
        return {
          label: "Pending",
          className: "bg-yellow-100 text-yellow-700",
          icon: <Clock size={16} />,
        };
    }
  };

  const handleLogout = () => {
    localStorage.removeItem("access_token");
    navigate("/login", { replace: true });
  };

  return (
    <div className="min-h-screen bg-[#F8FAFC]">

      {/* Header */}
      <header className="bg-[#172554] text-white px-5 sm:px-8 py-5 flex justify-between items-center">
        <h1 className="text-xl font-bold">
          SmartHire <span className="text-teal-400">AI</span>
        </h1>

        <button
          onClick={handleLogout}
          className="text-sm text-gray-200 hover:text-white"
        >
          Logout
        </button>
      </header>

      <main className="max-w-6xl mx-auto p-4 sm:p-8">

        <button
          onClick={() => navigate("/candidate/dashboard")}
          className="flex items-center gap-2 text-teal-700 hover:text-teal-900 font-medium mb-6"
        >
          <ArrowLeft size={18} />
          Back to Dashboard
        </button>

        <div className="mb-8">
          <h2 className="text-2xl sm:text-3xl font-bold text-[#172554]">
            My Applications
          </h2>

          <p className="text-gray-500 mt-2">
            Track the status of jobs you have applied for.
          </p>
        </div>

        {/* Application Count */}
        {!loading && !error && (
          <div className="bg-white rounded-xl border border-gray-100 shadow-sm p-5 mb-6">
            <p className="text-sm text-gray-500">
              Total Applications
            </p>

            <p className="text-3xl font-bold text-[#172554] mt-2">
              {applications.length}
            </p>
          </div>
        )}

        {/* Loading */}
        {loading && (
          <div className="bg-white rounded-xl p-12 text-center">
            <Loader2
              className="animate-spin text-teal-700 mx-auto"
              size={36}
            />
            <p className="text-gray-500 mt-4">
              Loading your applications...
            </p>
          </div>
        )}

        {/* Error */}
        {!loading && error && (
          <div className="bg-red-50 border border-red-200 rounded-xl p-6 text-red-700 flex items-center gap-3">
            <AlertCircle size={22} />
            {error}
          </div>
        )}

        {/* Empty State */}
        {!loading && !error && applications.length === 0 && (
          <div className="bg-white rounded-xl border border-gray-100 shadow-sm p-10 text-center">
            <BriefcaseBusiness
              size={48}
              className="text-gray-300 mx-auto"
            />

            <h3 className="text-lg font-semibold text-[#172554] mt-4">
              No Applications Yet
            </h3>

            <p className="text-gray-500 mt-2">
              You haven't applied for any jobs yet.
            </p>
          </div>
        )}

        {/* Application List */}
        {!loading && !error && applications.length > 0 && (
          <div className="space-y-5">

            {applications.map((application) => {
              const status = getStatusStyle(application.status);

              return (
                <div
                  key={application.id}
                  className="bg-white rounded-xl border border-gray-100 shadow-sm p-5 sm:p-6"
                >
                  <div className="flex flex-col sm:flex-row sm:justify-between sm:items-start gap-4">

                    <div>
                      <h3 className="text-lg font-bold text-[#172554]">
                        {application.job_title}
                      </h3>

                      <div className="flex flex-wrap gap-4 mt-3 text-sm text-gray-500">

                        <span className="flex items-center gap-1">
                          <MapPin size={16} />
                          {application.company_location}
                        </span>

                        <span className="flex items-center gap-1">
                          <BriefcaseBusiness size={16} />
                          {application.employment_type}
                        </span>

                      </div>
                    </div>

                    <span
                      className={`inline-flex items-center gap-2 px-3 py-2 rounded-full text-sm font-semibold w-fit ${status.className}`}
                    >
                      {status.icon}
                      {status.label}
                    </span>

                  </div>

                  <div className="border-t border-gray-100 mt-5 pt-4">

                    <p className="text-sm text-gray-500 flex items-center gap-2">
                      <Calendar size={16} />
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

                    <div className="mt-4">
                      <p className="text-sm font-semibold text-[#172554] flex items-center gap-2">
                        <FileText size={16} />
                        Cover Letter
                      </p>

                      <p className="text-sm text-gray-600 mt-2 leading-relaxed">
                        {application.cover_letter || "No cover letter provided."}
                      </p>
                    </div>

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

export default CandidateApplications;
