// Helpers for notifications and for planning an interview for later. No React in here, so `npm test` covers them.

export const MIN_LEAD_MINUTES = 5;
export const MAX_DAYS_AHEAD = 60;

// Where the dot in front of each kind of notification gets its colour
export const KIND_DOTS = {
  interview_reminder: "bg-sky-400",
  interview_waiting: "bg-amber-400",
  results_ready: "bg-emerald-400",
  practice_nudge: "bg-violet-400",
  candidate_scheduled: "bg-sky-400",
  candidate_started: "bg-violet-400",
  candidate_finished: "bg-emerald-400",
  ai_degraded: "bg-red-400",
};

/** The number on the bell: nothing for none, and "9+" for ten or more. */
export function badgeText(count) {
  if (!count || count < 1) return "";
  return count > 9 ? "9+" : String(count);
}

/** The bell's spoken name. */
export function bellLabel(count) {
  return count > 0 ? `Notifications, ${count} unread` : "Notifications";
}

/** `YYYY-MM-DDTHH:mm` in the browser's own time, which is what a datetime-local box wants. */
export function toLocalInputValue(date) {
  const pad = (n) => String(n).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}`;
}

/** What the datetime-local box holds, as the ISO time the server wants. */
export function localInputToIso(value) {
  return new Date(value).toISOString();
}

/** A message if the picked time cannot be used (the server checks the same rules), otherwise an empty string. */
export function scheduleProblem(value, now = Date.now()) {
  if (!value) return "Pick a date and time.";
  const time = new Date(value).getTime();
  if (Number.isNaN(time)) return "That is not a valid date and time.";
  if (time < now + MIN_LEAD_MINUTES * 60 * 1000) return `Pick a time at least ${MIN_LEAD_MINUTES} minutes from now, or start the interview now.`;
  if (time > now + MAX_DAYS_AHEAD * 24 * 60 * 60 * 1000) return `Pick a time within the next ${MAX_DAYS_AHEAD} days.`;
  return "";
}

/** "Fri, 5 Dec, 4:00 pm". `locale` and `timeZone` are only given by tests. */
export function formatPlanned(iso, locale, timeZone) {
  return new Date(iso).toLocaleString(locale, { weekday: "short", day: "numeric", month: "short", hour: "numeric", minute: "2-digit", timeZone });
}

/** What the admin should do about a failed test email. */
export function emailProblemHelp(result) {
  if (result.ok) return `It worked. A test email was sent to ${result.to}. Check that inbox (and the spam folder).`;
  switch (result.error_kind) {
    case "auth":
      return "The mail server refused the login. Check EMAIL_HOST_USER, and for Gmail use an App Password (16 letters, no spaces), not the normal account password.";
    case "connection":
      return "Could not reach the mail server. Check EMAIL_HOST and EMAIL_PORT, and that this computer can reach the internet.";
    case "timeout":
      return "The mail server took too long to answer. Try again, or check your connection.";
    case "refused":
      return "The mail server refused the message. Check the sender address (DEFAULT_FROM_EMAIL) and the admin's email address.";
    default:
      return "The test email could not be sent. The technical detail below may help.";
  }
}
