
import { useEffect, useState, useRef } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  LayoutDashboard,
  Users,
  FileText,
  User,
  Settings,
  LogOut,
  Bell,
  BrainCircuit,
  Menu,
  X,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
} from "lucide-react";

import {
  getAllCandidateSessions,
  type RecruiterInterviewSessionResponse,
} from "../../api/interview";
import { getCurrentUser, type User as UserType } from "../../api/auth";

const PAGE_SIZE = 5;

function RecruiterDashboard() {
  const navigate = useNavigate();
  const [isSidebarOpen, setIsSidebarOpen] = useState(false);
  const [isProfileOpen, setIsProfileOpen] = useState(false);
  const profileRef = useRef<HTMLDivElement>(null);

  const [user, setUser] = useState<UserType | null>(null);
  const [loadingUser, setLoadingUser] = useState(true);

  const [interviewSessions, setInterviewSessions] = useState<
    RecruiterInterviewSessionResponse[]
  >([]);
  const [loadingSessions, setLoadingSessions] = useState(true);
  const [sessionsError, setSessionsError] = useState("");

  const [candidatePage, setCandidatePage] = useState(1);
  const [historyPage, setHistoryPage] = useState(1);

  useEffect(() => {
    let isMounted = true;

    const fetchUser = async () => {
      const token = localStorage.getItem("access_token");

      if (!token) {
        if (isMounted) setLoadingUser(false);
        return;
      }

      try {
        const currentUser = await getCurrentUser(token);
        if (isMounted) setUser(currentUser);
      } catch (error) {
        console.error("Unable to fetch recruiter details:", error);
      } finally {
        if (isMounted) setLoadingUser(false);
      }
    };

    fetchUser();
    return () => {
      isMounted = false;
    };
  }, []);

  useEffect(() => {
    const handleOutsideClick = (event: MouseEvent) => {
      if (
        profileRef.current &&
        event.target instanceof Node &&
        !profileRef.current.contains(event.target)
      ) {
        setIsProfileOpen(false);
      }
    };

    document.addEventListener("mousedown", handleOutsideClick);
    return () => document.removeEventListener("mousedown", handleOutsideClick);
  }, []);

  useEffect(() => {
    let isMounted = true;

    const fetchInterviewSessions = async () => {
      try {
        setLoadingSessions(true);
        setSessionsError("");

        const data = await getAllCandidateSessions();
        if (isMounted) setInterviewSessions(data);
      } catch (error) {
        console.error("Failed to fetch interview sessions:", error);
        if (isMounted) setSessionsError("Unable to load interview sessions.");
      } finally {
        if (isMounted) setLoadingSessions(false);
      }
    };

    fetchInterviewSessions();
    return () => {
      isMounted = false;
    };
  }, []);

  const totalInterviews = interviewSessions.length;
  const completedInterviews = interviewSessions.filter(
    (session) => session.status === "completed"
  ).length;
  const inProgressInterviews = interviewSessions.filter(
    (session) => session.status === "in_progress"
  ).length;

  const completedScores = interviewSessions
    .filter(
      (session) =>
        session.status === "completed" &&
        typeof session.evaluation?.overall_score === "number"
    )
    .map((session) => session.evaluation!.overall_score);

  const averageScore = completedScores.length
    ? (
        completedScores.reduce((total, score) => total + score, 0) /
        completedScores.length
      ).toFixed(1)
    : "N/A";

  const candidateSessions = Object.values(
    interviewSessions.reduce<
      Record<
        number,
        {
          candidate_id: number;
          candidate_name: string;
          candidate_email: string;
          total_interviews: number;
          completed_interviews: number;
          scores: number[];
        }
      >
    >((groups, session) => {
      const candidateId = session.candidate_id;

      if (!groups[candidateId]) {
        groups[candidateId] = {
          candidate_id: candidateId,
          candidate_name: session.candidate_name,
          candidate_email: session.candidate_email,
          total_interviews: 0,
          completed_interviews: 0,
          scores: [],
        };
      }

      groups[candidateId].total_interviews++;

      if (session.status === "completed") {
        groups[candidateId].completed_interviews++;

        const score = session.evaluation?.overall_score;
        if (typeof score === "number") {
          groups[candidateId].scores.push(score);
        }
      }

      return groups;
    }, {})
  )
    .map((candidate) => ({
      ...candidate,
      average_score: candidate.scores.length
        ? Number(
            (
              candidate.scores.reduce((sum, score) => sum + score, 0) /
              candidate.scores.length
            ).toFixed(1)
          )
        : null,
    }))
    .sort((a, b) => a.candidate_name.localeCompare(b.candidate_name));

  const candidateTotalPages = Math.max(
    1,
    Math.ceil(candidateSessions.length / PAGE_SIZE)
  );
  const historyTotalPages = Math.max(
    1,
    Math.ceil(interviewSessions.length / PAGE_SIZE)
  );

  useEffect(() => {
    setCandidatePage((page) => Math.min(page, candidateTotalPages));
  }, [candidateTotalPages]);

  useEffect(() => {
    setHistoryPage((page) => Math.min(page, historyTotalPages));
  }, [historyTotalPages]);

  const paginatedCandidates = candidateSessions.slice(
    (candidatePage - 1) * PAGE_SIZE,
    candidatePage * PAGE_SIZE
  );

  const paginatedSessions = interviewSessions.slice(
    (historyPage - 1) * PAGE_SIZE,
    historyPage * PAGE_SIZE
  );

  const handleLogout = () => {
    localStorage.removeItem("access_token");
    navigate("/login", { replace: true });
  };

  const closeSidebar = () => setIsSidebarOpen(false);

  const firstLetter =
    user?.full_name?.trim().charAt(0).toUpperCase() || "R";

  const displayRole = user?.role
    ? user.role.charAt(0).toUpperCase() + user.role.slice(1)
    : "Recruiter";

  const Pagination = ({
    currentPage,
    totalPages,
    onPageChange,
    totalItems,
  }: {
    currentPage: number;
    totalPages: number;
    onPageChange: (page: number) => void;
    totalItems: number;
  }) => {
    const startItem =
      totalItems === 0 ? 0 : (currentPage - 1) * PAGE_SIZE + 1;
    const endItem = Math.min(currentPage * PAGE_SIZE, totalItems);

    return (
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 mt-5">
        <p className="text-sm text-gray-500">
          Showing{" "}
          <span className="font-medium text-gray-700">
            {startItem}-{endItem}
          </span>{" "}
          of{" "}
          <span className="font-medium text-gray-700">{totalItems}</span>
        </p>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => onPageChange(currentPage - 1)}
            disabled={currentPage === 1}
            className="inline-flex items-center gap-1 px-3 py-2 text-sm border border-gray-200 rounded-lg text-gray-700 hover:bg-gray-50 disabled:opacity-40 disabled:cursor-not-allowed"
          >
            <ChevronLeft size={16} /> Previous
          </button>

          {Array.from({ length: totalPages }, (_, index) => index + 1).map(
            (page) => (
              <button
                type="button"
                key={page}
                onClick={() => onPageChange(page)}
                aria-current={currentPage === page ? "page" : undefined}
                className={`w-9 h-9 rounded-lg text-sm font-medium ${
                  currentPage === page
                    ? "bg-teal-700 text-white"
                    : "border border-gray-200 text-gray-700 hover:bg-gray-50"
                }`}
              >
                {page}
              </button>
            )
          )}

          <button
            type="button"
            onClick={() => onPageChange(currentPage + 1)}
            disabled={currentPage === totalPages}
            className="inline-flex items-center gap-1 px-3 py-2 text-sm border border-gray-200 rounded-lg text-gray-700 hover:bg-gray-50 disabled:opacity-40 disabled:cursor-not-allowed"
          >
            Next <ChevronRight size={16} />
          </button>
        </div>
      </div>
    );
  };

  return (
    <div className="min-h-screen bg-[#F8FAFC] flex">
      {isSidebarOpen && (
        <div
          className="fixed inset-0 bg-black/50 z-40 md:hidden"
          onClick={closeSidebar}
        />
      )}

      {/* Desktop Sidebar */}
      <aside className="w-64 bg-[#172554] text-white hidden md:flex flex-col shrink-0">
        <div className="p-6 flex items-center gap-3 border-b border-white/10">
          <BrainCircuit size={30} className="text-teal-400" />
          <h1 className="text-xl font-bold">
            SmartHire <span className="text-teal-400">AI</span>
          </h1>
        </div>

        <nav className="flex-1 p-4 space-y-2">
          <a
            href="#"
            onClick={(e) => e.preventDefault()}
            className="flex items-center gap-3 p-3 rounded-lg bg-teal-700"
          >
            <LayoutDashboard size={20} />
            Dashboard
          </a>

          <Link
            to="/recruiter/candidates"
            className="flex items-center gap-3 p-3 rounded-lg text-gray-300 hover:bg-white/10"
          >
            <Users size={20} />
            Candidates
          </Link>

          <Link
            to="/profile"
            className="flex items-center gap-3 p-3 rounded-lg text-gray-300 hover:bg-white/10"
          >
            <User size={20} />
            My Profile
          </Link>

          <Link
            to="/settings"
            className="flex items-center gap-3 p-3 rounded-lg text-gray-300 hover:bg-white/10"
          >
            <Settings size={20} />
            Settings
          </Link>
        </nav>

        <div className="p-4 border-t border-white/10">
          <button
            onClick={handleLogout}
            className="flex items-center gap-3 p-3 text-gray-300 hover:text-white hover:bg-white/10 rounded-lg w-full transition"
          >
            <LogOut size={20} />
            Logout
          </button>
        </div>
      </aside>

      {/* Mobile Sidebar */}
      {isSidebarOpen && (
        <aside className="fixed inset-y-0 left-0 z-50 w-64 bg-[#172554] text-white flex flex-col shadow-xl md:hidden">
          <div className="p-6 flex items-center justify-between border-b border-white/10">
            <div className="flex items-center gap-3">
              <BrainCircuit size={30} className="text-teal-400" />
              <h1 className="text-xl font-bold">
                SmartHire <span className="text-teal-400">AI</span>
              </h1>
            </div>

            <button
              onClick={closeSidebar}
              aria-label="Close sidebar"
              className="text-gray-300 hover:text-white"
            >
              <X size={24} />
            </button>
          </div>

          <nav className="flex-1 p-4 space-y-2">
            <a
              href="#"
              onClick={(e) => {
                e.preventDefault();
                closeSidebar();
              }}
              className="flex items-center gap-3 p-3 rounded-lg bg-teal-700"
            >
              <LayoutDashboard size={20} />
              Dashboard
            </a>

            <Link
              to="/recruiter/candidates"
              onClick={closeSidebar}
              className="flex items-center gap-3 p-3 rounded-lg text-gray-300 hover:bg-white/10"
            >
              <Users size={20} />
              Candidates
            </Link>

            <Link
              to="/profile"
              onClick={closeSidebar}
              className="flex items-center gap-3 p-3 rounded-lg text-gray-300 hover:bg-white/10"
            >
              <User size={20} />
              My Profile
            </Link>

            <Link
              to="/settings"
              onClick={closeSidebar}
              className="flex items-center gap-3 p-3 rounded-lg text-gray-300 hover:bg-white/10"
            >
              <Settings size={20} />
              Settings
            </Link>
          </nav>

          <div className="p-4 border-t border-white/10">
            <button
              onClick={handleLogout}
              className="flex items-center gap-3 p-3 text-gray-300 hover:text-white hover:bg-white/10 rounded-lg w-full transition"
            >
              <LogOut size={20} />
              Logout
            </button>
          </div>
        </aside>
      )}

      <main className="flex-1 min-w-0">
        {/* Navbar */}
        <header className="bg-white border-b border-gray-200 px-4 sm:px-6 py-4 flex justify-between items-center">
          <div className="flex items-center gap-3">
            <button
              onClick={() => setIsSidebarOpen(true)}
              aria-label="Open sidebar"
              className="md:hidden text-[#172554] hover:bg-gray-100 p-2 rounded-lg transition"
            >
              <Menu size={24} />
            </button>

            <div>
              <h2 className="text-lg sm:text-xl font-bold text-[#172554]">
                Recruiter Dashboard
              </h2>
              <p className="text-xs sm:text-sm text-gray-500">
                Manage your interview activities
              </p>
            </div>
          </div>

          <div className="flex items-center gap-3 sm:gap-5">
            <button
              aria-label="Notifications"
              className="text-gray-500 hover:text-[#172554]"
            >
              <Bell size={21} />
            </button>

            <div className="relative" ref={profileRef}>
              <button
                type="button"
                onClick={() => setIsProfileOpen(!isProfileOpen)}
                aria-expanded={isProfileOpen}
                className="flex items-center gap-2 sm:gap-3 hover:bg-gray-50 p-2 rounded-xl transition"
              >
                <div className="w-10 h-10 rounded-full bg-teal-100 text-teal-800 flex items-center justify-center font-bold text-lg shrink-0">
                  {loadingUser ? "..." : firstLetter}
                </div>

                <div className="hidden sm:block text-left">
                  <p className="text-sm font-semibold text-[#172554]">
                    {user?.full_name || "Recruiter"}
                  </p>
                  <p className="text-xs text-gray-500">Company Account</p>
                </div>

                <ChevronDown
                  size={16}
                  className={`text-gray-500 transition-transform ${
                    isProfileOpen ? "rotate-180" : ""
                  }`}
                />
              </button>

              {isProfileOpen && (
                <div className="absolute right-0 top-full mt-3 w-72 bg-white rounded-xl shadow-xl border border-gray-100 z-50 overflow-hidden">
                  <div className="bg-[#172554] p-5 text-white">
                    <div className="flex items-center gap-3">
                      <div className="w-12 h-12 rounded-full bg-teal-400 text-[#172554] flex items-center justify-center text-xl font-bold">
                        {firstLetter}
                      </div>
                      <div className="min-w-0">
                        <p className="font-semibold truncate">
                          {loadingUser
                            ? "Loading..."
                            : user?.full_name || "Recruiter"}
                        </p>
                        <p className="text-xs text-gray-300">{displayRole}</p>
                      </div>
                    </div>
                  </div>

                  <div className="p-4 space-y-4">
                    <div>
                      <p className="text-xs text-gray-500 mb-1">Full Name</p>
                      <p className="text-sm font-medium text-[#172554] break-words">
                        {user?.full_name || "Not available"}
                      </p>
                    </div>

                    <div>
                      <p className="text-xs text-gray-500 mb-1">
                        Email Address
                      </p>
                      <p className="text-sm font-medium text-[#172554] break-all">
                        {user?.email || "Not available"}
                      </p>
                    </div>

                    <div>
                      <p className="text-xs text-gray-500 mb-1">Role</p>
                      <span className="inline-block bg-teal-50 text-teal-800 text-xs font-semibold px-3 py-1 rounded-full">
                        {displayRole}
                      </span>
                    </div>

                    <div className="border-t border-gray-100 pt-3 flex flex-col gap-2">
                      <Link
                        to="/profile"
                        onClick={() => setIsProfileOpen(false)}
                        className="text-sm text-[#172554] hover:text-teal-700 font-medium"
                      >
                        View My Profile
                      </Link>
                      <button
                        onClick={handleLogout}
                        className="text-left text-sm text-red-600 hover:text-red-700 font-medium"
                      >
                        Logout
                      </button>
                    </div>
                  </div>
                </div>
              )}
            </div>
          </div>
        </header>

        <div className="p-4 sm:p-6 md:p-8">
          <div className="mb-8">
            <h1 className="text-2xl font-bold text-[#172554]">
              Welcome, {user?.full_name || "Recruiter"}! 👋
            </h1>
            <p className="text-gray-500 mt-2">
              Monitor candidate interviews and performance.
            </p>
          </div>

          {/* Statistics */}
          <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-3 gap-6">
            <div className="bg-white p-6 rounded-xl shadow-sm border border-gray-100">
              <div className="w-12 h-12 bg-blue-50 rounded-lg flex items-center justify-center">
                <Users className="text-blue-700" size={24} />
              </div>
              <p className="text-gray-500 mt-4 text-sm">Total Interviews</p>
              <h3 className="text-3xl font-bold text-[#172554] mt-1">
                {loadingSessions ? "..." : totalInterviews}
              </h3>
            </div>

            <div className="bg-white p-6 rounded-xl shadow-sm border border-gray-100">
              <div className="w-12 h-12 bg-green-50 rounded-lg flex items-center justify-center">
                <FileText className="text-green-700" size={24} />
              </div>
              <p className="text-gray-500 mt-4 text-sm">
                Completed Interviews
              </p>
              <h3 className="text-3xl font-bold text-[#172554] mt-1">
                {loadingSessions ? "..." : completedInterviews}
              </h3>
            </div>

            <div className="bg-white p-6 rounded-xl shadow-sm border border-gray-100">
              <div className="w-12 h-12 bg-purple-50 rounded-lg flex items-center justify-center">
                <BrainCircuit className="text-purple-700" size={24} />
              </div>
              <p className="text-gray-500 mt-4 text-sm">In Progress</p>
              <h3 className="text-3xl font-bold text-[#172554] mt-1">
                {loadingSessions ? "..." : inProgressInterviews}
              </h3>
            </div>

            <div className="bg-white p-6 rounded-xl shadow-sm border border-gray-100">
              <div className="w-12 h-12 bg-orange-50 rounded-lg flex items-center justify-center">
                <FileText className="text-orange-700" size={24} />
              </div>
              <p className="text-gray-500 mt-4 text-sm">
                Average Interview Score
              </p>
              <h3 className="text-3xl font-bold text-[#172554] mt-1">
                {loadingSessions
                  ? "..."
                  : averageScore === "N/A"
                    ? "N/A"
                    : `${averageScore}%`}
              </h3>
            </div>
          </div>

          {/* Candidate Performance */}
          <div className="mt-8 bg-white rounded-xl border border-gray-100 shadow-sm p-6">
            <h2 className="text-xl font-bold text-[#172554]">
              Candidate Performance
            </h2>
            <p className="text-sm text-gray-500 mt-2">
              Interview history and performance summary of candidates.
            </p>

            {loadingSessions ? (
              <p className="mt-6 text-sm text-gray-500">
                Loading candidates...
              </p>
            ) : sessionsError ? (
              <p className="mt-6 text-sm text-red-500">{sessionsError}</p>
            ) : candidateSessions.length === 0 ? (
              <p className="mt-6 text-sm text-gray-500">
                No candidate interview records available yet.
              </p>
            ) : (
              <>
                <div className="overflow-x-auto mt-6">
                  <table className="w-full text-left">
                    <thead>
                      <tr className="border-b text-sm text-gray-500">
                        <th className="py-3 pr-4">Candidate</th>
                        <th className="py-3 px-4">Total Interviews</th>
                        <th className="py-3 px-4">Completed</th>
                        <th className="py-3 px-4">Average Score</th>
                      </tr>
                    </thead>
                    <tbody>
                      {paginatedCandidates.map((candidate) => (
                        <tr
                          key={candidate.candidate_id}
                          className="border-b last:border-0"
                        >
                          <td className="py-4 pr-4">
                            <p className="font-medium text-gray-800">
                              {candidate.candidate_name}
                            </p>
                            <p className="text-xs text-gray-500 mt-1">
                              {candidate.candidate_email}
                            </p>
                          </td>
                          <td className="py-4 px-4">
                            {candidate.total_interviews}
                          </td>
                          <td className="py-4 px-4">
                            {candidate.completed_interviews}
                          </td>
                          <td className="py-4 px-4 font-semibold text-green-600">
                            {candidate.average_score !== null
                              ? `${candidate.average_score}%`
                              : "Not evaluated"}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>

                <Pagination
                  currentPage={candidatePage}
                  totalPages={candidateTotalPages}
                  onPageChange={setCandidatePage}
                  totalItems={candidateSessions.length}
                />
              </>
            )}
          </div>

          {/* Interview History */}
          <div className="mt-8 bg-white rounded-xl border border-gray-100 shadow-sm p-6">
            <h2 className="text-xl font-bold text-[#172554]">
              Interview History
            </h2>
            <p className="text-sm text-gray-500 mt-2">
              Detailed records of candidate interview sessions.
            </p>

            {loadingSessions ? (
              <p className="mt-6 text-sm text-gray-500">
                Loading interview history...
              </p>
            ) : sessionsError ? (
              <p className="mt-6 text-sm text-red-500">{sessionsError}</p>
            ) : interviewSessions.length === 0 ? (
              <p className="mt-6 text-sm text-gray-500">
                No interview history available.
              </p>
            ) : (
              <>
                <div className="overflow-x-auto mt-6">
                  <table className="w-full text-left">
                    <thead>
                      <tr className="border-b text-sm text-gray-500">
                        <th className="py-3 pr-4">Candidate</th>
                        <th className="py-3 px-4">Interview Type</th>
                        <th className="py-3 px-4">Difficulty</th>
                        <th className="py-3 px-4">Date</th>
                        <th className="py-3 px-4">Status</th>
                        <th className="py-3 px-4">Score</th>
                        <th className="py-3 px-4">Report</th>
                      </tr>
                    </thead>
                    <tbody>
                      {paginatedSessions.map((session) => (
                        <tr
                          key={session.id}
                          className="border-b last:border-0 text-sm"
                        >
                          <td className="py-4 pr-4 font-medium text-gray-800">
                            {session.candidate_name}
                          </td>
                          <td className="py-4 px-4 capitalize">
                            {session.interview_type}
                          </td>
                          <td className="py-4 px-4 capitalize">
                            {session.difficulty}
                          </td>
                          <td className="py-4 px-4 text-gray-600">
                            {session.started_at
                              ? new Date(
                                  session.started_at
                                ).toLocaleDateString()
                              : "N/A"}
                          </td>
                          <td className="py-4 px-4">
                            <span
                              className={`px-2 py-1 rounded-full text-xs font-medium ${
                                session.status === "completed"
                                  ? "bg-green-100 text-green-700"
                                  : "bg-blue-100 text-blue-700"
                              }`}
                            >
                              {session.status.replace("_", " ")}
                            </span>
                          </td>
                          <td className="py-4 px-4 font-semibold">
                            {typeof session.evaluation?.overall_score ===
                            "number"
                              ? `${session.evaluation.overall_score}%`
                              : "N/A"}
                          </td>
                          <td className="py-4 px-4">
                            {session.status === "completed" &&
                            session.evaluation ? (
                              <button
                                onClick={() =>
                                  navigate(
                                    `/recruiter/interview-report/${session.id}`
                                  )
                                }
                                className="text-blue-600 hover:text-blue-800 font-medium"
                              >
                                View Report
                              </button>
                            ) : (
                              <span className="text-gray-400">
                                Not available
                              </span>
                            )}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>

                <Pagination
                  currentPage={historyPage}
                  totalPages={historyTotalPages}
                  onPageChange={setHistoryPage}
                  totalItems={interviewSessions.length}
                />
              </>
            )}
          </div>
        </div>
      </main>
    </div>
  );
}

export default RecruiterDashboard;
