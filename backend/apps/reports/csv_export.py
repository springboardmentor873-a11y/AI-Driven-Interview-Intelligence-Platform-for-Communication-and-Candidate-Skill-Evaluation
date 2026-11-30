"""CSV export of a recruiter's candidates (Milestone 4, Day 5)."""
import csv
from io import StringIO

from apps.analytics import recruiter, services

MAX_ROWS = 5000
HEADERS = [
    "Name", "Email", "Interviews started", "Interviews scored", "Average score", "Best score", "Latest score", "Latest rating",
    "Trend", "Trend points to", *[services.PART_LABELS[name] + " (average)" for name in services.PARTS], "Last interview",
]


def cell(value):
    """A value that is safe to open in a spreadsheet. Text that starts like a formula gets a leading apostrophe."""
    if isinstance(value, str) and value[:1] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + value
    return "" if value is None else value


def build(user, *, interview_type=None, search=""):
    """The CSV text (starting with a byte-order mark so Excel reads accents correctly) and how many candidates it has."""
    rows, offset = [], 0
    while len(rows) < MAX_ROWS:
        page = recruiter.candidate_rows(user, interview_type=interview_type, search=search, sort="average", limit=recruiter.MAX_LIMIT, offset=offset)
        rows += page["results"]
        offset += recruiter.MAX_LIMIT
        if offset >= page["count"]:
            break
    rows = rows[:MAX_ROWS]

    out = StringIO()
    writer = csv.writer(out, lineterminator="\r\n")
    writer.writerow(HEADERS)
    for row in rows:
        who = row["candidate"]
        writer.writerow([cell(value) for value in [
            who["name"], who["email"], row["sessions"], row["interviews"], row["average_overall"], row["best_overall"], row["latest_overall"],
            row["latest_rating"]["label"] if row["latest_rating"] else "", row["direction"].replace("_", " "), row["predicted_next"],
            *[row["parts"][name] for name in services.PARTS], row["last_interview_at"][:10] if row["last_interview_at"] else "",
        ]])
    return "\ufeff" + out.getvalue(), len(rows)
