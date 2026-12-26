import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  AlertCircle,
  CalendarClock,
  CheckCircle2,
  Clock,
  Edit3,
  PlayCircle,
  Plus,
  RefreshCw,
  Trash2,
  XCircle,
} from "lucide-react";
import { Badge, EmptyState, PageHeading, SectionTitle } from "../components/UI";
import { reminderApi } from "../lib/api";

const COMMON_TIMEZONES = [
  "UTC",
  "Asia/Kolkata",
  "America/New_York",
  "America/Chicago",
  "America/Los_Angeles",
  "Europe/London",
  "Europe/Berlin",
  "Asia/Singapore",
  "Australia/Sydney",
];

function getDetectedTimezone() {
  try {
    return Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC";
  } catch {
    return "UTC";
  }
}

function getDefaultLocalDateTimeInput(hoursAhead = 2) {
  const dt = new Date(Date.now() + hoursAhead * 3600 * 1000);
  const pad = (n) => String(n).padStart(2, "0");
  return `${dt.getFullYear()}-${pad(dt.getMonth() + 1)}-${pad(dt.getDate())}T${pad(dt.getHours())}:${pad(dt.getMinutes())}`;
}

function toDatetimeLocalValue(isoString) {
  if (!isoString) return getDefaultLocalDateTimeInput();
  const dt = new Date(isoString);
  if (Number.isNaN(dt.getTime())) return getDefaultLocalDateTimeInput();
  const pad = (n) => String(n).padStart(2, "0");
  return `${dt.getFullYear()}-${pad(dt.getMonth() + 1)}-${pad(dt.getDate())}T${pad(dt.getHours())}:${pad(dt.getMinutes())}`;
}

function formatInTimezone(isoString, tzName) {
  if (!isoString) return "";
  try {
    return new Date(isoString).toLocaleString(undefined, {
      dateStyle: "medium",
      timeStyle: "short",
      timeZone: tzName || undefined,
    });
  } catch {
    return new Date(isoString).toLocaleString();
  }
}

export default function Reminders() {
  const detectedTz = getDetectedTimezone();
  const tzOptions = COMMON_TIMEZONES.includes(detectedTz)
    ? COMMON_TIMEZONES
    : [detectedTz, ...COMMON_TIMEZONES];

  const [reminders, setReminders] = useState([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [errorMsg, setErrorMsg] = useState("");
  const [successMsg, setSuccessMsg] = useState("");
  const [editingId, setEditingId] = useState(null);

  // Form fields
  const [jobRole, setJobRole] = useState("Software Engineer");
  const [category, setCategory] = useState("Technical");
  const [difficulty, setDifficulty] = useState("Intermediate");
  const [localDateTime, setLocalDateTime] = useState(getDefaultLocalDateTimeInput(2));
  const [timezoneName, setTimezoneName] = useState(detectedTz);
  const [notes, setNotes] = useState("");

  const fetchReminders = async () => {
    setLoading(true);
    setErrorMsg("");
    try {
      const res = await reminderApi.list();
      setReminders(res.data || []);
    } catch (err) {
      setErrorMsg(err?.message || "Unable to load practice reminders.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchReminders();
  }, []);

  const resetForm = () => {
    setEditingId(null);
    setJobRole("Software Engineer");
    setCategory("Technical");
    setDifficulty("Intermediate");
    setLocalDateTime(getDefaultLocalDateTimeInput(2));
    setTimezoneName(detectedTz);
    setNotes("");
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setErrorMsg("");
    setSuccessMsg("");

    const parsedDate = new Date(localDateTime);
    if (Number.isNaN(parsedDate.getTime())) {
      setErrorMsg("Please choose a valid reminder date and time.");
      return;
    }
    if (parsedDate.getTime() <= Date.now()) {
      setErrorMsg("Reminder date and time must be in the future.");
      return;
    }

    const payload = {
      job_role: jobRole.trim() || "Software Engineer",
      category,
      difficulty,
      scheduled_for: parsedDate.toISOString(),
      timezone_name: timezoneName,
      notes: notes.trim() || null,
    };

    setSaving(true);
    try {
      if (editingId) {
        await reminderApi.update(editingId, payload);
        setSuccessMsg("Practice reminder updated successfully.");
      } else {
        await reminderApi.create(payload);
        setSuccessMsg("Practice reminder scheduled successfully.");
      }
      resetForm();
      await fetchReminders();
    } catch (err) {
      setErrorMsg(err?.message || "Failed to save practice reminder.");
    } finally {
      setSaving(false);
    }
  };

  const startEdit = (rem) => {
    setEditingId(rem.id);
    setJobRole(rem.job_role);
    setCategory(rem.category);
    setDifficulty(rem.difficulty);
    setLocalDateTime(toDatetimeLocalValue(rem.scheduled_for));
    setTimezoneName(rem.timezone_name || detectedTz);
    setNotes(rem.notes || "");
    setErrorMsg("");
    setSuccessMsg("");
  };

  const handleCancel = async (rem) => {
    setErrorMsg("");
    setSuccessMsg("");
    try {
      await reminderApi.cancel(rem.id);
      setSuccessMsg(`Cancelled reminder for ${rem.job_role}.`);
      await fetchReminders();
    } catch (err) {
      setErrorMsg(err?.message || "Could not cancel reminder.");
    }
  };

  const handleDelete = async (rem) => {
    setErrorMsg("");
    setSuccessMsg("");
    try {
      await reminderApi.remove(rem.id);
      setSuccessMsg(`Removed reminder for ${rem.job_role}.`);
      if (editingId === rem.id) resetForm();
      await fetchReminders();
    } catch (err) {
      setErrorMsg(err?.message || "Could not delete reminder.");
    }
  };

  const getStatusBadge = (status) => {
    if (status === "notified") {
      return (
        <Badge variant="green" icon={CheckCircle2}>
          Reminder Sent
        </Badge>
      );
    }
    if (status === "cancelled") {
      return <Badge variant="slate">Cancelled</Badge>;
    }
    return (
      <Badge variant="blue" icon={Clock}>
        Scheduled
      </Badge>
    );
  };

  return (
    <div className="max-w-5xl">
      <PageHeading
        eyebrow="PRACTICE SCHEDULE"
        title="Interview Practice Reminders"
        description="Schedule upcoming mock interview sessions with timezone support. In-app alerts (and optional email when enabled) trigger when due, or automatically recover after free-tier service sleep on wake-up."
        action={
          <button
            type="button"
            onClick={fetchReminders}
            disabled={loading}
            className="btn-secondary text-xs"
          >
            <RefreshCw size={14} className={loading ? "animate-spin" : ""} />
            <span>Refresh</span>
          </button>
        }
      />

      {errorMsg && (
        <div className="mb-6 p-3.5 bg-red-50 border border-red-200 text-red-700 text-xs rounded-lg flex items-center justify-between">
          <div className="flex items-center gap-2">
            <AlertCircle size={15} />
            <span>{errorMsg}</span>
          </div>
          <button type="button" onClick={() => setErrorMsg("")} className="font-bold underline">
            Dismiss
          </button>
        </div>
      )}

      {successMsg && (
        <div className="mb-6 p-3.5 bg-emerald-50 border border-emerald-200 text-emerald-800 text-xs rounded-lg flex items-center justify-between">
          <div className="flex items-center gap-2">
            <CheckCircle2 size={15} />
            <span>{successMsg}</span>
          </div>
          <button type="button" onClick={() => setSuccessMsg("")} className="font-bold underline">
            Dismiss
          </button>
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Create / Edit Form */}
        <div className="panel lg:col-span-5">
          <SectionTitle
            title={editingId ? "Edit Practice Reminder" : "Schedule a Practice Session"}
            subtitle={
              editingId
                ? "Update date, time, timezone, or focus track"
                : "Reserve a future time slot to stay consistent"
            }
          />

          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label htmlFor="rem-role" className="field-label">
                Target Role
              </label>
              <input
                id="rem-role"
                type="text"
                required
                minLength={2}
                maxLength={100}
                value={jobRole}
                onChange={(e) => setJobRole(e.target.value)}
                className="w-full h-10 px-3 border border-slate-300 rounded-lg text-xs text-slate-800 bg-white outline-none focus:border-indigo-600"
                placeholder="e.g., Full Stack Developer"
              />
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label htmlFor="rem-category" className="field-label">
                  Interview Track
                </label>
                <select
                  id="rem-category"
                  value={category}
                  onChange={(e) => setCategory(e.target.value)}
                  className="w-full h-10 px-3 border border-slate-300 rounded-lg text-xs text-slate-800 bg-white outline-none focus:border-indigo-600"
                >
                  <option value="Technical">Technical</option>
                  <option value="Behavioral">Behavioral</option>
                  <option value="HR">HR</option>
                  <option value="Mixed">Mixed</option>
                </select>
              </div>
              <div>
                <label htmlFor="rem-difficulty" className="field-label">
                  Difficulty
                </label>
                <select
                  id="rem-difficulty"
                  value={difficulty}
                  onChange={(e) => setDifficulty(e.target.value)}
                  className="w-full h-10 px-3 border border-slate-300 rounded-lg text-xs text-slate-800 bg-white outline-none focus:border-indigo-600"
                >
                  <option value="Beginner">Beginner</option>
                  <option value="Intermediate">Intermediate</option>
                  <option value="Advanced">Advanced</option>
                </select>
              </div>
            </div>

            <div>
              <label htmlFor="rem-datetime" className="field-label">
                Date & Time
              </label>
              <input
                id="rem-datetime"
                type="datetime-local"
                required
                value={localDateTime}
                onChange={(e) => setLocalDateTime(e.target.value)}
                className="w-full h-10 px-3 border border-slate-300 rounded-lg text-xs text-slate-800 bg-white outline-none focus:border-indigo-600"
              />
            </div>

            <div>
              <label htmlFor="rem-timezone" className="field-label">
                Timezone
              </label>
              <select
                id="rem-timezone"
                value={timezoneName}
                onChange={(e) => setTimezoneName(e.target.value)}
                className="w-full h-10 px-3 border border-slate-300 rounded-lg text-xs text-slate-800 bg-white outline-none focus:border-indigo-600"
              >
                {tzOptions.map((tz) => (
                  <option key={tz} value={tz}>
                    {tz}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label htmlFor="rem-notes" className="field-label">
                Focus Notes (Optional)
              </label>
              <textarea
                id="rem-notes"
                rows={2}
                maxLength={500}
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
                className="w-full p-3 border border-slate-300 rounded-lg text-xs text-slate-800 bg-white outline-none focus:border-indigo-600 resize-none"
                placeholder="Topics or system design areas to focus on..."
              />
            </div>

            <div className="flex items-center gap-2 pt-1">
              <button
                type="submit"
                disabled={saving}
                className="btn-brand text-xs flex-1 justify-center"
              >
                <Plus size={14} />
                <span>
                  {saving
                    ? "Saving..."
                    : editingId
                      ? "Save Changes"
                      : "Schedule Reminder"}
                </span>
              </button>
              {editingId && (
                <button
                  type="button"
                  onClick={resetForm}
                  className="btn-secondary text-xs"
                >
                  Cancel Edit
                </button>
              )}
            </div>
          </form>
        </div>

        {/* Reminders List */}
        <div className="panel lg:col-span-7">
          <SectionTitle
            title="Your Scheduled Reminders"
            subtitle={`${reminders.length} reminder(s) configured`}
          />

          {loading ? (
            <div className="py-12 text-center text-xs text-slate-500">
              Loading your scheduled reminders...
            </div>
          ) : reminders.length > 0 ? (
            <div className="space-y-3" data-testid="reminders-list">
              {reminders.map((rem) => (
                <div
                  key={rem.id}
                  className="p-4 rounded-xl border border-slate-200 bg-slate-50/50 flex flex-col sm:flex-row sm:items-center justify-between gap-3"
                >
                  <div className="space-y-1">
                    <div className="flex items-center gap-2 flex-wrap">
                      <span className="font-bold text-sm text-slate-900">{rem.job_role}</span>
                      <Badge variant="slate">
                        {rem.category} · {rem.difficulty}
                      </Badge>
                      {getStatusBadge(rem.status)}
                    </div>
                    <div className="text-xs text-slate-600 flex items-center gap-1.5">
                      <CalendarClock size={13} className="text-indigo-600" />
                      <span>
                        {formatInTimezone(rem.scheduled_for, rem.timezone_name)} ({rem.timezone_name})
                      </span>
                    </div>
                    {rem.notes && (
                      <p className="text-xs text-slate-500 italic">{rem.notes}</p>
                    )}
                  </div>

                  <div className="flex items-center gap-1.5 flex-wrap self-start sm:self-center">
                    <Link
                      to={`/app/interview?role=${encodeURIComponent(rem.job_role)}&category=${encodeURIComponent(rem.category)}&difficulty=${encodeURIComponent(rem.difficulty)}`}
                      className="btn-secondary text-xs py-1.5 px-2.5"
                    >
                      <PlayCircle size={13} />
                      <span>Start Now</span>
                    </Link>
                    {rem.status === "scheduled" && (
                      <>
                        <button
                          type="button"
                          onClick={() => startEdit(rem)}
                          className="btn-secondary text-xs py-1.5 px-2.5"
                          aria-label={`Edit reminder for ${rem.job_role}`}
                        >
                          <Edit3 size={13} />
                          <span>Edit</span>
                        </button>
                        <button
                          type="button"
                          onClick={() => handleCancel(rem)}
                          className="btn-secondary text-xs py-1.5 px-2.5 text-amber-700 hover:bg-amber-50 border-amber-200"
                          aria-label={`Cancel reminder for ${rem.job_role}`}
                        >
                          <XCircle size={13} />
                          <span>Cancel</span>
                        </button>
                      </>
                    )}
                    <button
                      type="button"
                      onClick={() => handleDelete(rem)}
                      className="icon-btn text-slate-400 hover:text-red-600 hover:bg-red-50"
                      aria-label={`Delete reminder for ${rem.job_role}`}
                      title="Delete reminder"
                    >
                      <Trash2 size={14} />
                    </button>
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <EmptyState
              icon={CalendarClock}
              title="No reminders scheduled"
              description="Create a practice reminder using the form to build a consistent mock interview routine."
            />
          )}
        </div>
      </div>
    </div>
  );
}
