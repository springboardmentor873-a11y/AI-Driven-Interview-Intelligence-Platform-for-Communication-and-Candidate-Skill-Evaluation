"""The PDF performance summary of one candidate (Milestone 4, Day 5).

It is written from the same analytics the pages show (apps/analytics), so the numbers always agree with the screen:
  * a candidate's own summary comes from `services.candidate_analytics` (all their interviews),
  * a recruiter's candidate report comes from `recruiter.candidate_report` (only interviews on that recruiter's templates).
"""
from django.utils import timezone
from reportlab.lib.units import mm

from apps.interviews.models import InterviewType
from apps.scoring.models import Score

from . import pdf
from .pdf import P, WIDTH, bullets, colored, grid, heading, key_values, line_chart, score_rows, spacer, tiles, tone

TYPE_LABELS = dict(InterviewType.choices)
DIRECTIONS = {"improving": "improving", "steady": "steady", "declining": "declining", "not_enough_data": "not enough interviews yet (needs 3)"}
SERIES = [
    {"name": "Overall", "key": "overall", "color": pdf.colors.HexColor("#6d28d9"), "bold": True},
    {"name": "Communication", "key": "communication", "color": pdf.colors.HexColor("#0ea5e9")},
    {"name": "Confidence", "key": "confidence", "color": pdf.colors.HexColor("#f59e0b")},
    {"name": "Technical", "key": "technical_relevance", "color": pdf.colors.HexColor("#10b981")},
    {"name": "Professionalism", "key": "professionalism", "color": pdf.colors.HexColor("#ec4899")},
]


def _change(value):
    return "—" if value is None else ("+" if value > 0 else "−" if value < 0 else "") + pdf.score_text(abs(value))


def _topics(data):
    rows = [[t["name"], str(t["answers"]), colored(pdf.score_text(t["average"]), tone(t["average"]))] for t in data["by_category"][:8]]
    return grid(["Topic", "Answers", "Average"], rows, [WIDTH - 40 * mm, 20 * mm, 20 * mm], ["LEFT", "RIGHT", "RIGHT"]) if rows else None


def build(data, *, audience, name, email=None, joined=None, now=None):
    """`data` is a candidate_analytics or candidate_report dictionary, `audience` is "candidate" or "recruiter"."""
    now = now or timezone.now()
    overall, trend = data["overall"], data["trend"]
    mine = audience == "candidate"
    title = "Performance summary" if mine else "Candidate report"
    kind = data["filter"]["interview_type"]

    story = [P(title, "title"), P(name, "subtitle"), spacer(3)]
    period = f"{pdf.when(trend[0]['date'])} to {pdf.when(trend[-1]['date'])}" if trend else None
    story.append(key_values([
        ("Email", email), ("Joined", pdf.when(joined) if joined else None),
        ("Interviews", f"{data['summary']['scored']} scored" + (f" of {data['summary']['sessions_total']} started" if data["summary"]["sessions_total"] != data["summary"]["scored"] else "")
         + ("" if mine else " on your templates")),
        ("Period", period), ("Type", TYPE_LABELS.get(kind) if kind else "All interview types"),
    ]))

    story += heading("At a glance")
    rating = overall["rating"]["label"] if overall["rating"] else None
    story.append(tiles([
        ("Average score", pdf.score_text(overall["average"]), f"best {pdf.score_text(overall['best'])}", tone(overall["average"])),
        ("Latest score", pdf.score_text(overall["latest"]), rating, tone(overall["latest"])),
        ("Progress", _change(overall["change"]), "since the first interview" if overall["change"] is not None else "needs 2 interviews", None),
        ("Trend", DIRECTIONS[overall["direction"]].split(" (")[0].capitalize(), f"points to about {pdf.score_text(overall['predicted_next'])} next" if overall["predicted_next"] is not None else "needs 3 interviews", None, 13),
    ]))

    story += heading("Scores over time")
    labels = [pdf.when(row["date"]).rsplit(" ", 1)[0] for row in trend]
    story.append(line_chart(labels, [{**s, "values": [row[s["key"]] for row in trend]} for s in SERIES]))
    story.append(P("Oldest interview on the left. A gap in a line means that part could not be measured in that interview.", "small"))

    story += heading("Skills")
    story.append(score_rows([
        (p["label"], p["recent_average"], f"{p['weight']}% of score · best {pdf.score_text(p['best'])} · latest {pdf.score_text(p['latest'])} · {DIRECTIONS[p['direction']].split(' (')[0]}")
        for p in data["parts"]
    ]))
    story.append(P("Each bar is the average of the latest 5 interviews.", "small"))

    strengths = data.get("strengths") or [
        {"label": p["label"], "recent_average": p["recent_average"]} for p in sorted(data["parts"], key=lambda p: -(p["recent_average"] or 0))
        if p["recent_average"] is not None and p["recent_average"] >= pdf.WATCH_BELOW
    ][:3]
    story += heading("Strengths")
    story += bullets([f"{s['label']}: {pdf.score_text(s['recent_average'])} on average" for s in strengths], empty="No skill is at 75 or above yet.")

    story += heading("Where to focus" if mine else "Weak areas")
    if data["weak_areas"]:
        for area in data["weak_areas"]:
            risk = "Needs work" if area["risk"] == "high" else "Keep an eye on it"
            story.append(pdf.markup(f"<b>{pdf.text(area['label'])}</b> <font color='#6b7280'>· {pdf.text(risk)}</font>", "body", spaceBefore=7))
            story.append(P(area["reason"], "cell"))
            if area.get("tip"):
                story.append(P("Tip: " + area["tip"], "small"))
    else:
        story.append(P("Nothing needs work right now." if overall["samples"] >= 3 else "Weak areas appear after a few interviews.", "small"))

    if data["by_type"]:
        story += heading("By interview type")
        story.append(grid(
            ["Type", "Interviews", "Average", "Best", "Latest"],
            [[t["label"], str(t["interviews"]), colored(pdf.score_text(t["average_overall"]), tone(t["average_overall"])), pdf.score_text(t["best_overall"]), pdf.score_text(t["latest_overall"])] for t in data["by_type"]],
            [WIDTH - 4 * 22 * mm, 22 * mm, 22 * mm, 22 * mm, 22 * mm], ["LEFT", "RIGHT", "RIGHT", "RIGHT", "RIGHT"],
        ))
    topics = _topics(data)
    if topics:
        story += heading("By question topic") + [topics, P("Weakest first. A skipped question counts as 0.", "small")]
    if data.get("by_template"):
        story += heading("By template")
        story.append(grid(
            ["Template", "Interviews", "Average", "Best", "Latest"],
            [[t["title"], str(t["interviews"]), colored(pdf.score_text(t["average_overall"]), tone(t["average_overall"])), pdf.score_text(t["best_overall"]), pdf.score_text(t["latest_overall"])] for t in data["by_template"]],
            [WIDTH - 4 * 22 * mm, 22 * mm, 22 * mm, 22 * mm, 22 * mm], ["LEFT", "RIGHT", "RIGHT", "RIGHT", "RIGHT"],
        ))

    standing = data.get("ranking") if mine else data.get("standing")
    if standing and standing.get("available"):
        story += heading("How this compares")
        story.append(P(
            f"The average is higher than {standing['percentile']}% of the other {standing['candidates_compared'] - 1} candidates"
            + ("" if mine else " who took interviews on your templates") + ". Nobody else is named.", "body"))

    if trend:
        story += heading("Recent interviews")
        rows = []
        for row in reversed(trend[-12:]):
            label = row["title"] or f"{TYPE_LABELS.get(row['interview_type'], '')} interview"
            rows.append([pdf.when(row["date"]), label, TYPE_LABELS.get(row["interview_type"], ""), colored(pdf.score_text(row["overall"]), tone(row["overall"])), Score.Rating(row["rating"]).label if row["rating"] else "—"])
        story.append(grid(["Date", "Interview", "Type", "Score", "Rating"], rows, [24 * mm, WIDTH - 24 * mm - 26 * mm - 16 * mm - 32 * mm, 26 * mm, 16 * mm, 32 * mm], ["LEFT", "LEFT", "LEFT", "RIGHT", "LEFT"]))

    story += heading("How to read this report")
    story += bullets([
        "The overall score combines four parts: communication 30%, confidence 25%, technical relevance 30% and professionalism 15%.",
        "Ratings: Excellent from 90, Good from 75, Average from 60, Needs Improvement from 40, Poor below 40.",
        "The trend and the 'points to' numbers come from a straight line through the latest interviews. They are estimates, not promises.",
    ])
    footer = f"Confidential: {'your own results' if mine else 'for the recruiter who owns these templates'}. Generated {pdf.when(now, with_time=True)}."
    return pdf.build_pdf(story, title=title, subject=f"{title} for {name}", footer=footer)
