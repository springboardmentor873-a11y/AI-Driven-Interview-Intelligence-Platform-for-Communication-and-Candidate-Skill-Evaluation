import test from "node:test";
import assert from "node:assert/strict";
import { badgeText, bellLabel, emailProblemHelp, formatPlanned, localInputToIso, scheduleProblem, toLocalInputValue } from "./notifications.js";

test("badgeText", () => {
  assert.deepEqual([0, 1, 9, 10, 250, undefined, null, -3].map(badgeText), ["", "1", "9", "9+", "9+", "", "", ""]);
});

test("bellLabel says how many are unread", () => {
  assert.equal(bellLabel(0), "Notifications");
  assert.equal(bellLabel(3), "Notifications, 3 unread");
});

test("toLocalInputValue pads and uses local time", () => {
  assert.equal(toLocalInputValue(new Date(2026, 0, 5, 7, 4)), "2026-01-05T07:04");
  assert.equal(toLocalInputValue(new Date(2026, 11, 25, 23, 59)), "2026-12-25T23:59");
});

test("localInputToIso round-trips a local time", () => {
  const local = new Date(2026, 11, 5, 16, 30);
  assert.equal(new Date(localInputToIso(toLocalInputValue(local))).getTime(), local.getTime());
});

test("scheduleProblem enforces the same rules as the server", () => {
  const now = new Date(2026, 10, 30, 12, 0).getTime();
  const at = (minutes) => toLocalInputValue(new Date(now + minutes * 60000));
  assert.match(scheduleProblem("", now), /Pick a date/);
  assert.match(scheduleProblem("nonsense", now), /not a valid/);
  assert.match(scheduleProblem(at(-60), now), /at least 5 minutes/);
  assert.match(scheduleProblem(at(4), now), /at least 5 minutes/);
  assert.equal(scheduleProblem(at(6), now), "");
  assert.equal(scheduleProblem(at(60 * 24 * 59), now), "");
  assert.match(scheduleProblem(at(60 * 24 * 61), now), /within the next 60 days/);
});

test("formatPlanned", () => {
  const text = formatPlanned("2026-12-05T10:30:00Z", "en-GB", "UTC"); // the wording follows the viewer's language
  assert.ok(text.includes("Sat") && text.includes("5 Dec") && text.includes("10:30"), text);
});

test("emailProblemHelp explains each kind of failure", () => {
  assert.match(emailProblemHelp({ ok: true, to: "a***@gmail.com" }), /test email was sent to a\*\*\*@gmail.com/);
  assert.match(emailProblemHelp({ ok: false, error_kind: "auth" }), /App Password/);
  assert.match(emailProblemHelp({ ok: false, error_kind: "connection" }), /EMAIL_HOST/);
  assert.match(emailProblemHelp({ ok: false, error_kind: "timeout" }), /too long/);
  assert.match(emailProblemHelp({ ok: false, error_kind: "refused" }), /DEFAULT_FROM_EMAIL/);
  assert.match(emailProblemHelp({ ok: false, error_kind: "other" }), /could not be sent/);
});
