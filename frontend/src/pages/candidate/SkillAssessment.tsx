
import { useEffect, useState } from "react";
import {
  LayoutDashboard,
  FileText,
  Video,
  BrainCircuit,
  User,
  Settings,
  LogOut,
  ClipboardList,
  ArrowLeft,
  Loader2,
  AlertCircle,
  CheckCircle2,
  Target,
  TrendingUp,
  BookOpen,
} from "lucide-react";

import { Link, useNavigate } from "react-router-dom";

import {
  getMyResumeSkills,
  type ResumeSkillsResponse,
} from "../../api/auth";

import {
  getMyInterviewSessions,
  type InterviewSessionResponse,
  type SkillWiseScore,
} from "../../api/interview";

interface AggregatedSkill {
  name: string;
  score: number;
  totalQuestions: number;
}

const getRating = (score: number) => {
  if (score >= 90) return "Excellent";
  if (score >= 75) return "Good";
  if (score >= 60) return "Average";
  if (score >= 40) return "Needs Improvement";
  return "Poor";
};

const getScoreColor = (score: number) => {
  if (score >= 75) return "text-green-700";
  if (score >= 60) return "text-amber-700";
  return "text-red-700";
};

const getProgressColor = (score: number) => {
  if (score >= 75) return "bg-green-500";
  if (score >= 60) return "bg-amber-500";
  return "bg-red-500";
};

const flattenResumeSkills = (data: ResumeSkillsResponse) => {
  const categories = [
    {
      name: "Programming Languages",
      skills: data.skills.programming_languages,
    },
    {
      name: "Frameworks & Libraries",
      skills: data.skills.frameworks_and_libraries,
    },
    {
      name: "Databases",
      skills: data.skills.databases,
    },
    {
      name: "Tools & Platforms",
      skills: data.skills.tools_and_platforms,
    },
    {
      name: "Core Concepts",
      skills: data.skills.core_concepts,
    },
    {
      name: "Soft Skills",
      skills: data.skills.soft_skills,
    },
    {
      name: "Other Skills",
      skills: data.skills.other_skills,
    },
  ];

  return categories.flatMap((category) =>
    (category.skills || []).map((skill) => ({
      name: skill,
      category: category.name,
    }))
  );
};

function SkillAssessment() {
  const navigate = useNavigate();

  const [resumeData, setResumeData] =
    useState<ResumeSkillsResponse | null>(null);

  const [sessions, setSessions] =
    useState<InterviewSessionResponse[]>([]);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let isMounted = true;

    const loadSkillAssessment = async () => {
      setLoading(true);
      setError("");

      try {
        const [resumeResponse, sessionResponse] =
          await Promise.all([
            getMyResumeSkills(),
            getMyInterviewSessions(),
          ]);

        if (isMounted) {
          setResumeData(resumeResponse);
          setSessions(sessionResponse);
        }
      } catch (err: unknown) {
        console.error("Skill assessment loading error:", err);

        if (isMounted) {
          setError(
            "Unable to load skill assessment data. Please try again."
          );
        }
      } finally {
        if (isMounted) {
          setLoading(false);
        }
      }
    };

    loadSkillAssessment();

    return () => {
      isMounted = false;
    };
  }, []);

  const handleLogout = () => {
    localStorage.removeItem("access_token");
    navigate("/login", { replace: true });
  };

  // Collect scores from completed interview sessions.
  const scoreMap: Record<
    string,
    { weightedScore: number; totalQuestions: number }
  > = {};

  const recommendations = new Set<string>();
  const areasToImprove = new Set<string>();

  sessions
    .filter(
      (session) =>
        session.status === "completed" && session.evaluation
    )
    .forEach((session) => {
      const evaluation = session.evaluation;

      if (!evaluation) return;

      Object.entries(
        evaluation.skill_wise_scores || {}
      ).forEach(([skillName, details]: [string, SkillWiseScore]) => {
        const key = skillName.trim().toLowerCase();

        if (!key) return;

        if (!scoreMap[key]) {
          scoreMap[key] = {
            weightedScore: 0,
            totalQuestions: 0,
          };
        }

        const questionCount = details.total_questions || 0;

        scoreMap[key].weightedScore +=
          details.score * questionCount;

        scoreMap[key].totalQuestions += questionCount;
      });

      evaluation.recommendations?.forEach((item) =>
        recommendations.add(item)
      );

      evaluation.areas_to_improve?.forEach((item) =>
        areasToImprove.add(item)
      );
    });

  const resumeSkills = resumeData
    ? flattenResumeSkills(resumeData)
    : [];

  const assessedSkills: AggregatedSkill[] = [];
  const unassessedSkills: {
    name: string;
    category: string;
  }[] = [];

  const processedSkills = new Set<string>();

  resumeSkills.forEach((skill) => {
    const key = skill.name.trim().toLowerCase();

    if (processedSkills.has(key)) return;

    processedSkills.add(key);

    const result = scoreMap[key];

    if (result && result.totalQuestions > 0) {
      assessedSkills.push({
        name: skill.name,
        score: Math.round(
          result.weightedScore / result.totalQuestions
        ),
        totalQuestions: result.totalQuestions,
      });
    } else {
      unassessedSkills.push(skill);
    }
  });

  // Also include evaluated skills that are not present
  // in the currently extracted resume skills.
  Object.entries(scoreMap).forEach(([key, result]) => {
    if (
      result.totalQuestions > 0 &&
      !processedSkills.has(key)
    ) {
      assessedSkills.push({
        name: key,
        score: Math.round(
          result.weightedScore / result.totalQuestions
        ),
        totalQuestions: result.totalQuestions,
      });
    }
  });

  const totalResumeSkills = resumeSkills.length;

  const averageScore =
    assessedSkills.length > 0
      ? Math.round(
          assessedSkills.reduce(
            (sum, skill) => sum + skill.score, 0
          ) / assessedSkills.length
        )
      : 0;

  const completedInterviews = sessions.filter(
    (session) =>
      session.status === "completed" && session.evaluation
  ).length;

  return (
    <div className="min-h-screen bg-[#F8FAFC] flex">

      {/* Sidebar */}
      <aside className="w-64 bg-[#172554] text-white hidden md:flex flex-col shrink-0">
        <div className="p-6 flex items-center gap-3 border-b border-white/10">
          <BrainCircuit size={30} className="text-teal-400" />
          <h1 className="text-xl font-bold">
            SmartHire <span className="text-teal-400">AI</span>
          </h1>
        </div>

        <nav className="flex-1 p-4 space-y-2">
          <Link
            to="/candidate/dashboard"
            className="flex items-center gap-3 p-3 rounded-lg text-gray-300 hover:bg-white/10"
          >
            <LayoutDashboard size={20} />
            Dashboard
          </Link>

          <Link
            to="/candidate/resume"
            className="flex items-center gap-3 p-3 rounded-lg text-gray-300 hover:bg-white/10"
          >
            <FileText size={20} />
            My Resume
          </Link>

          <Link
            to="/candidate/interview"
            className="flex items-center gap-3 p-3 rounded-lg text-gray-300 hover:bg-white/10"
          >
            <Video size={20} />
            Mock Interviews
          </Link>

          <Link
            to="/candidate/interview/history"
            className="flex items-center gap-3 p-3 rounded-lg text-gray-300 hover:bg-white/10"
          >
            <ClipboardList size={20} />
            Interview History
          </Link>

          <Link
            to="/candidate/skill-assessment"
            className="flex items-center gap-3 p-3 rounded-lg bg-teal-700 text-white"
          >
            <BrainCircuit size={20} />
            Skill Assessment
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
            className="flex items-center gap-3 p-3 text-gray-300 hover:text-white hover:bg-white/10 rounded-lg w-full"
          >
            <LogOut size={20} />
            Logout
          </button>
        </div>
      </aside>

      {/* Main Content */}
      <main className="flex-1 min-w-0">

        <header className="bg-white border-b border-gray-200 px-6 py-5">
          <h2 className="text-xl font-bold text-[#172554]">
            Skill Assessment
          </h2>
          <p className="text-sm text-gray-500 mt-1">
            Track your skills and identify areas for improvement.
          </p>
        </header>

        <div className="p-4 sm:p-6 md:p-8 max-w-7xl mx-auto">

          <Link
            to="/candidate/dashboard"
            className="inline-flex items-center gap-2 text-sm font-semibold text-teal-700 hover:text-teal-900 mb-6"
          >
            <ArrowLeft size={17} />
            Back to Dashboard
          </Link>

          <div className="mb-8">
            <h1 className="text-2xl font-bold text-[#172554]">
              My Skill Assessment
            </h1>
            <p className="text-gray-500 mt-2">
              Understand your performance based on your resume
              skills and completed AI interviews.
            </p>
          </div>

          {loading ? (
            <div className="bg-white rounded-2xl border p-12 text-center">
              <Loader2
                className="animate-spin text-teal-700 mx-auto mb-3"
                size={32}
              />
              <p className="text-gray-600">
                Loading your skill assessment...
              </p>
            </div>
          ) : error ? (
            <div className="bg-white rounded-2xl border p-8 text-center">
              <AlertCircle
                className="text-red-500 mx-auto mb-3"
                size={32}
              />
              <p className="text-gray-700 mb-4">{error}</p>
              <button
                onClick={() => window.location.reload()}
                className="bg-teal-700 text-white px-5 py-2 rounded-lg"
              >
                Retry
              </button>
            </div>
          ) : (
            <>
              {/* Overview Cards */}
              <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-5 mb-8">

                <div className="bg-white border rounded-xl p-5">
                  <div className="flex items-center justify-between">
                    <p className="text-sm text-gray-500">
                      Resume Skills
                    </p>
                    <BookOpen className="text-blue-600" />
                  </div>
                  <h2 className="text-3xl font-bold text-[#172554] mt-3">
                    {totalResumeSkills}
                  </h2>
                  <p className="text-xs text-gray-500 mt-1">
                    Extracted from your resume
                  </p>
                </div>

                <div className="bg-white border rounded-xl p-5">
                  <div className="flex items-center justify-between">
                    <p className="text-sm text-gray-500">
                      Assessed Skills
                    </p>
                    <CheckCircle2 className="text-green-600" />
                  </div>
                  <h2 className="text-3xl font-bold text-[#172554] mt-3">
                    {assessedSkills.length}
                  </h2>
                  <p className="text-xs text-gray-500 mt-1">
                    Evaluated through interviews
                  </p>
                </div>

                <div className="bg-white border rounded-xl p-5">
                  <div className="flex items-center justify-between">
                    <p className="text-sm text-gray-500">
                      Not Yet Assessed
                    </p>
                    <Target className="text-amber-600" />
                  </div>
                  <h2 className="text-3xl font-bold text-[#172554] mt-3">
                    {unassessedSkills.length}
                  </h2>
                  <p className="text-xs text-gray-500 mt-1">
                    Skills awaiting evaluation
                  </p>
                </div>

                <div className="bg-white border rounded-xl p-5">
                  <div className="flex items-center justify-between">
                    <p className="text-sm text-gray-500">
                      Average Skill Score
                    </p>
                    <TrendingUp className="text-teal-600" />
                  </div>
                  <h2 className="text-3xl font-bold text-[#172554] mt-3">
                    {assessedSkills.length > 0
                      ? `${averageScore}/100`
                      : "N/A"}
                  </h2>
                  <p className="text-xs text-gray-500 mt-1">
                    Across assessed skills
                  </p>
                </div>
              </div>

              {/* Skill Performance */}
              <section className="bg-white border border-gray-200 rounded-2xl p-6 mb-8">
                <div className="flex items-center gap-2 mb-2">
                  <BrainCircuit
                    className="text-teal-700"
                    size={23}
                  />
                  <h2 className="text-lg font-bold text-[#172554]">
                    Skill Performance
                  </h2>
                </div>

                <p className="text-sm text-gray-500 mb-6">
                  Your average scores from completed AI interviews.
                </p>

                {assessedSkills.length > 0 ? (
                  <div className="space-y-6">
                    {assessedSkills
                      .sort((a, b) => b.score - a.score)
                      .map((skill) => (
                        <div key={skill.name}>
                          <div className="flex flex-col sm:flex-row sm:justify-between sm:items-center gap-2 mb-2">
                            <div>
                              <h3 className="font-semibold text-gray-800">
                                {skill.name}
                              </h3>
                              <p className="text-xs text-gray-500">
                                {skill.totalQuestions} question(s)
                                evaluated
                              </p>
                            </div>

                            <div className="sm:text-right">
                              <p className={`text-xl font-bold ${getScoreColor(skill.score)}`}>
                                {skill.score}/100
                              </p>
                              <p className="text-xs text-gray-500">
                                {getRating(skill.score)}
                              </p>
                            </div>
                          </div>

                          <div className="w-full bg-gray-100 rounded-full h-2.5 overflow-hidden">
                            <div
                              className={`h-2.5 rounded-full ${getProgressColor(skill.score)}`}
                              style={{ width: `${skill.score}%` }}
                            />
                          </div>
                        </div>
                      ))}
                  </div>
                ) : (
                  <div className="bg-slate-50 rounded-xl p-8 text-center">
                    <Target
                      className="mx-auto text-gray-400 mb-3"
                      size={32}
                    />
                    <h3 className="font-semibold text-gray-700">
                      No assessed skills yet
                    </h3>
                    <p className="text-sm text-gray-500 mt-2">
                      Complete an AI mock interview to receive
                      skill-wise scores.
                    </p>
                    <Link
                      to="/candidate/interview"
                      className="inline-flex mt-4 bg-teal-700 text-white px-5 py-2.5 rounded-lg text-sm font-semibold"
                    >
                      Start Mock Interview
                    </Link>
                  </div>
                )}
              </section>

              {/* Resume Skills */}
              <section className="bg-white border border-gray-200 rounded-2xl p-6 mb-8">
                <h2 className="text-lg font-bold text-[#172554] mb-2">
                  Skills from Your Resume
                </h2>
                <p className="text-sm text-gray-500 mb-5">
                  These skills were extracted from your uploaded resume.
                </p>

                {resumeSkills.length > 0 ? (
                  <div className="space-y-5">
                    {[
                      "Programming Languages",
                      "Frameworks & Libraries",
                      "Databases",
                      "Tools & Platforms",
                      "Core Concepts",
                      "Soft Skills",
                      "Other Skills",
                    ].map((category) => {
                      const categorySkills = resumeSkills.filter(
                        (skill) => skill.category === category
                      );

                      if (categorySkills.length === 0) return null;

                      return (
                        <div key={category}>
                          <h3 className="text-sm font-semibold text-gray-700 mb-3">
                            {category}
                          </h3>
                          <div className="flex flex-wrap gap-2">
                            {categorySkills.map((skill) => {
                              const isAssessed = Boolean(
                                scoreMap[
                                  skill.name.trim().toLowerCase()
                                ]?.totalQuestions
                              );

                              return (
                                <span
                                  key={`${category}-${skill.name}`}
                                  className={`px-3 py-1.5 rounded-lg text-xs font-medium border ${
                                    isAssessed
                                      ? "bg-green-50 text-green-800 border-green-200"
                                      : "bg-slate-50 text-slate-600 border-slate-200"
                                  }`}
                                  title={
                                    isAssessed
                                      ? "Assessed in an interview"
                                      : "Not yet assessed"
                                  }
                                >
                                  {skill.name}
                                  {isAssessed ? " ✓" : ""}
                                </span>
                              );
                            })}
                          </div>
                        </div>
                      );
                    })}
                  </div>
                ) : (
                  <p className="text-sm text-gray-500">
                    No extracted resume skills found. Upload and
                    analyze your resume first.
                  </p>
                )}
              </section>

              {/* AI Recommendations */}
              <section className="bg-white border border-gray-200 rounded-2xl p-6 mb-8">
                <div className="flex items-center gap-2 mb-5">
                  <BrainCircuit
                    className="text-teal-700"
                    size={22}
                  />
                  <h2 className="text-lg font-bold text-[#172554]">
                    AI Improvement Recommendations
                  </h2>
                </div>

                {recommendations.size > 0 ||
                areasToImprove.size > 0 ? (
                  <div className="space-y-5">
                    {areasToImprove.size > 0 && (
                      <div>
                        <h3 className="font-semibold text-gray-800 mb-3">
                          Areas to Improve
                        </h3>
                        <ul className="space-y-2">
                          {[...areasToImprove].map((item, index) => (
                            <li
                              key={index}
                              className="flex gap-2 text-sm text-gray-600"
                            >
                              <Target
                                size={17}
                                className="text-amber-600 shrink-0 mt-0.5"
                              />
                              {item}
                            </li>
                          ))}
                        </ul>
                      </div>
                    )}

                    {recommendations.size > 0 && (
                      <div>
                        <h3 className="font-semibold text-gray-800 mb-3">
                          Recommended Actions
                        </h3>
                        <ul className="space-y-2">
                          {[...recommendations].map((item, index) => (
                            <li
                              key={index}
                              className="flex gap-2 text-sm text-gray-600"
                            >
                              <CheckCircle2
                                size={17}
                                className="text-teal-600 shrink-0 mt-0.5"
                              />
                              {item}
                            </li>
                          ))}
                        </ul>
                      </div>
                    )}
                  </div>
                ) : (
                  <p className="text-sm text-gray-500">
                    Complete an AI interview to receive personalized
                    improvement recommendations.
                  </p>
                )}
              </section>

              {/* Interview Summary */}
              <section className="bg-[#172554] rounded-2xl p-6 text-white">
                <h2 className="text-lg font-bold">
                  Your Assessment Progress
                </h2>
                <p className="text-sm text-slate-300 mt-2">
                  You have completed {completedInterviews} interview(s)
                  with saved AI evaluations.
                </p>

                <Link
                  to="/candidate/interview"
                  className="inline-flex items-center gap-2 mt-5 bg-white text-[#172554] px-5 py-2.5 rounded-lg font-semibold text-sm hover:bg-slate-100"
                >
                  Practice More Skills
                  <TrendingUp size={17} />
                </Link>
              </section>
            </>
          )}
        </div>
      </main>
    </div>
  );
}

export default SkillAssessment;
