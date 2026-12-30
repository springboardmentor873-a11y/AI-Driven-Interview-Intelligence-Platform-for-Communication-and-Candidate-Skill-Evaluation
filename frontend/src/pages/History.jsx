import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  BookOpen,
  Search,
  Filter,
  Clock,
  PlayCircle,
  ExternalLink,
  ChevronRight,
  ArrowRight,
} from "lucide-react";
import { PageHeading, Badge, SectionTitle, EmptyState } from "../components/UI";
import { candidateApi } from "../lib/api";
import { formatStatus } from "../lib/status";

export default function History() {
  const [interviews, setInterviews] = useState([]);
  const [loading, setLoading] = useState(true);
  const [searchQuery, setSearchQuery] = useState("");
  const [categoryFilter, setCategoryFilter] = useState("all");

  const fetchInterviews = () => {
    setLoading(true);
    candidateApi
      .getInterviews(100, 0)
      .then((res) => {
        setInterviews(res.data || []);
      })
      .catch(() => {
        setInterviews([]);
      })
      .finally(() => {
        setLoading(false);
      });
  };

  useEffect(() => {
    fetchInterviews();
  }, []);

  const filteredInterviews = interviews.filter((iv) => {
    const ivCat = (iv.category || "").toLowerCase();
    const filterVal = categoryFilter.toLowerCase();
    const matchesCategory =
      categoryFilter === "all" ||
      ivCat === filterVal ||
      (filterVal === "behavioral" && ivCat === "behavioural");
    const q = searchQuery.trim().toLowerCase();
    const matchesQuery =
      !q ||
      (iv.job_role && iv.job_role.toLowerCase().includes(q)) ||
      ivCat.includes(q) ||
      (iv.difficulty && iv.difficulty.toLowerCase().includes(q));
    return matchesCategory && matchesQuery;
  });

  const formatDuration = (seconds) => {
    if (!seconds) return "0 min";
    const mins = Math.floor(seconds / 60);
    const secs = seconds % 60;
    return `${mins}m ${secs}s`;
  };

  return (
    <div>
      <PageHeading
        eyebrow="PREPARATION LOG"
        title="Interview History"
        description="Revisit your completed practice sessions, review recorded answers, and monitor your consistency over time."
        action={
          <Link to="/app/interview" className="btn-brand text-xs">
            <PlayCircle size={15} />
            <span>New Practice Session</span>
          </Link>
        }
      />

      {/* Filter and Search Bar */}
      <div className="panel mb-6 p-4">
        <div className="flex flex-col sm:flex-row items-center gap-3 justify-between">
          <div className="field-wrap flex-1 w-full sm:max-w-md">
            <Search size={16} />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search by role, track, or difficulty..."
            />
          </div>

          <div className="flex items-center gap-2 w-full sm:w-auto">
            <select
              value={categoryFilter}
              onChange={(e) => setCategoryFilter(e.target.value)}
              className="h-10 px-3 border border-line rounded-lg text-xs bg-white text-ink-primary outline-none focus:border-brand-600"
            >
              <option value="all">All Tracks</option>
              <option value="technical">Technical</option>
              <option value="behavioral">Behavioral</option>
              <option value="hr">HR</option>
              <option value="mixed">Mixed</option>
            </select>
          </div>
        </div>
      </div>

      {/* Sessions Table */}
      <div className="panel mb-6">
        <SectionTitle
          title="Completed Interview Sessions"
          subtitle={
            interviews.length > 0
              ? `Displaying ${filteredInterviews.length} of ${interviews.length} session(s)`
              : "No sessions recorded yet"
          }
        />

        {loading ? (
          <div className="py-16 text-center text-xs text-ink-secondary">
            Loading your interview records...
          </div>
        ) : filteredInterviews.length > 0 ? (
          <div className="data-table-container">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Job Role</th>
                  <th>Track</th>
                  <th>Difficulty</th>
                  <th>Questions</th>
                  <th>Duration</th>
                  <th>Score / Status</th>
                  <th>Date</th>
                  <th className="text-right">Action</th>
                </tr>
              </thead>
              <tbody>
                {filteredInterviews.map((iv) => (
                  <tr key={iv.id}>
                    <td>
                      <span className="font-semibold text-ink-primary">
                        {iv.job_role || "Software Engineer"}
                      </span>
                    </td>
                    <td>
                      <span className="text-ink-primary">
                        {iv.category} Track
                      </span>
                    </td>
                    <td>
                      <Badge variant="slate">{iv.difficulty}</Badge>
                    </td>
                    <td>{iv.question_count} questions</td>
                    <td>{formatDuration(iv.duration_seconds)}</td>
                    <td>
                      {iv.status === "in_progress" ? (
                        <Badge variant="amber">In Progress</Badge>
                      ) : iv.score !== null ? (
                        <span className="font-bold text-ink-primary">{iv.score}%</span>
                      ) : (
                        <Badge variant="green">{formatStatus(iv.status)}</Badge>
                      )}
                    </td>
                    <td className="text-xs text-ink-secondary">
                      {new Date(iv.created_at).toLocaleDateString()}
                    </td>
                    <td className="text-right">
                      {iv.status === "in_progress" ? (
                        <Link
                          to={`/app/interview?session_id=${iv.id}`}
                          className="btn-primary text-xs py-1 px-3"
                        >
                          <span>Resume Interview</span>
                          <ChevronRight size={13} />
                        </Link>
                      ) : (
                        <Link
                          to={`/app/report?id=${iv.id}`}
                          className="btn-secondary text-xs py-1 px-3"
                        >
                          <span>View Assessment</span>
                          <ChevronRight size={13} />
                        </Link>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <EmptyState
            icon={BookOpen}
            title={
              interviews.length === 0
                ? "You haven't completed an interview yet"
                : "No sessions match your search filter"
            }
            description={
              interviews.length === 0
                ? "Configure and complete your first mock interview. Your responses and performance metrics will be preserved here."
                : "Try adjusting your track filter or clearing your search term."
            }
            action={
              interviews.length === 0 ? (
                <Link to="/app/interview" className="btn-primary text-xs">
                  <PlayCircle size={14} />
                  <span>Start Your First Interview</span>
                </Link>
              ) : (
                <button
                  onClick={() => {
                    setSearchQuery("");
                    setCategoryFilter("all");
                  }}
                  className="btn-secondary text-xs"
                >
                  Clear Filters
                </button>
              )
            }
          />
        )}
      </div>
    </div>
  );
}
