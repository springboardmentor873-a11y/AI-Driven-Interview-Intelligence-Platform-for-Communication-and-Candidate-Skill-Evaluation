
"""
The PDF report of one finished interview (Milestone 4, Day 5).

Two versions come from the same data:
  * "candidate": what the candidate sees on the results page, including
    written feedback and practice advice.
  * "recruiter": scores and speech measurements only. AI-written
    feedback is coaching meant for the candidate and may quote what
    they said, so it is excluded, as is any transcript.

See docs/api.md, Reports.
"""

from django.utils import timezone

from apps.analytics.recruiter import display_name
from apps.interviews.serializers import SessionSerializer
from apps.scoring.models import Score

from . import pdf
from .pdf import (
    P,
    WIDTH,
    bullets,
    colored,
    grid,
    heading,
    key_values,
    score_rows,
    spacer,
    tiles,
    together,
    tone,
)

from reportlab.lib.units import mm


PART_LABELS = {
    "communication": "Communication",
    "confidence": "Confidence",
    "technical_relevance": "Technical relevance",
    "professionalism": "Professionalism",
}

RESULT_LABELS = {
    "analyzed": "Answered",
    "skipped": "Skipped",
    "no_transcript": "No words captured",
    "not_analyzed": "Not analysed",
}

EXPRESSIONS = {
    "smile": "smiling",
    "neutral": "neutral",
    "tense": "tense",
    "raised": "raised eyebrows",
}


def _speech_rows(summary):
    """Label and value for each speech or presence number that could be measured."""

    if not summary or not summary.get("answers_analyzed"):
        return []

    rows = [
        ("Words spoken", summary.get("total_words")),
        (
            "Average pace",
            f"{summary['average_wpm']} words per minute"
            if summary.get("average_wpm") is not None
            else None,
        ),
    ]

    # Filler words
    fillers = summary.get("top_fillers") or []

    filler_text = f"{summary.get('total_fillers', 0)} in total"

    if fillers:
        most_used = ", ".join(
            "{} {}".format(item["word"], item["count"])
            for item in fillers
        )
        filler_text += f" (most used: {most_used})"

    rows.append(("Filler words", filler_text))

    # Eye contact
    if summary.get("average_eye_contact_pct") is not None:
        rows.append(
            (
                "Eye contact",
                f"{summary['average_eye_contact_pct']:g}% of the time "
                "the camera could see the face",
            )
        )

        looks = summary.get("look_away_events", 0)

        rows.append(
            (
                "Looked away",
                f"{looks} {'time' if looks == 1 else 'times'}",
            )
        )

    # Speaking confidence
    if summary.get("average_confidence") is not None:
        rows.append(
            (
                "Speaking confidence",
                f"{pdf.score_text(summary['average_confidence'])} out of 100",
            )
        )

    # Response delay
    if summary.get("average_response_delay") is not None:
        pauses = summary.get("long_pauses", 0)

        rows.append(
            (
                "Time to start answering",
                f"{summary['average_response_delay']:g} seconds on average "
                f"({pauses} long {'pause' if pauses == 1 else 'pauses'})",
            )
        )

    # Facial expressions
    shares = summary.get("expression_shares") or {}

    shown = [
        f"{EXPRESSIONS[name]} {value:g}%"
        for name, value in shares.items()
        if value and name in EXPRESSIONS
    ]

    if shown:
        rows.append(("Facial expression", ", ".join(shown)))

    return rows


def _feedback(feedback):
    """Build written feedback for the candidate report."""

    if not feedback:
        return [
            P(
                "No written feedback has been created for this interview yet.",
                "small",
            )
        ]

    story = []

    if feedback.get("summary"):
        story.append(P(feedback["summary"]))

    story.append(
        P(
            "Written by the AI."
            if feedback.get("source") == "ai"
            else (
                "Written from the scores by built-in rules, "
                "because the AI was not available."
            ),
            "small",
        )
    )

    sections = (
        ("Strengths", "strengths"),
        ("Areas to improve", "weaknesses"),
        ("Suggestions", "suggestions"),
        ("Practice recommendations", "practice_recommendations"),
    )

    for title, key in sections:
        if feedback.get(key):
            story += [
                pdf.spacer(2),
                P(title, "cellb"),
            ] + bullets(feedback[key])

    # Learning resources
    resources = feedback.get("learning_resources") or []

    if resources:
        lines = []

        for item in resources:
            line = item.get("title", "")

            if item.get("type"):
                line += f" ({item['type']})"

            if item.get("why"):
                line += f": {item['why']}"

            if item.get("search"):
                line += f" Search for: “{item['search']}”."

            lines.append(line)

        story += [
            pdf.spacer(2),
            P("What to learn next", "cellb"),
        ] + bullets(lines)

    return story


def build(session, audience, now=None):
    """
    Generate the interview report as PDF bytes.

    audience must be "candidate" or "recruiter".
    """

    if audience not in ("candidate", "recruiter"):
        raise ValueError(
            "audience must be either 'candidate' or 'recruiter'"
        )

    now = now or timezone.now()

    data = SessionSerializer(
        session,
        context={"include_questions": True},
    ).data

    score = data["score"]
    candidate = session.candidate

    name = display_name(
        candidate.first_name,
        candidate.last_name,
        candidate.email,
    )

    heading_text = (
        data["template_title"]
        or f"{session.get_interview_type_display()} interview"
    )

    counts = score["counts"]

    seconds = (
        (session.ended_at - session.started_at).total_seconds()
        if session.started_at and session.ended_at
        else None
    )

    # Header
    story = [
        P("Interview report", "title"),
        P(heading_text, "subtitle"),
        spacer(3),
    ]

    story.append(
        key_values(
            [
                ("Candidate", f"{name} ({candidate.email})"),
                (
                    "Interview",
                    " · ".join(
                        part
                        for part in (
                            session.get_interview_type_display(),
                            session.difficulty.title()
                            if session.difficulty
                            else "",
                            session.domain,
                        )
                        if part
                    ),
                ),
                ("Template", data["template_title"]),
                (
                    "Date",
                    pdf.when(
                        session.ended_at or session.created_at,
                        with_time=True,
                    ),
                ),
            ]
        )
    )

    # Overall score
    story += heading("Score")

    rating = score["rating_label"] or "Not rated"

    story.append(
        tiles(
            [
                (
                    "Overall score",
                    f"{pdf.score_text(score['overall'])} / 100",
                    rating,
                    tone(score["overall"]),
                ),
                (
                    "Questions answered",
                    f"{counts['answered']} of {counts['questions_total']}",
                    (
                        f"{counts['skipped']} skipped"
                        if counts["skipped"]
                        else "none skipped"
                    ),
                    None,
                ),
                (
                    "Time taken",
                    pdf.duration_text(seconds),
                    None,
                    None,
                ),
            ]
        )
    )

    story.append(spacer(3))

    # Category scores
    story.append(
        score_rows(
            [
                (
                    PART_LABELS[key],
                    score[key],
                    (
                        f"{round(Score.WEIGHTS[key] * 100)}% "
                        "of the overall score"
                        if score[key] is not None
                        else "Could not be measured"
                    ),
                )
                for key in PART_LABELS
            ]
        )
    )

    # Missing score information
    if score["missing"]:
        names = ", ".join(
            PART_LABELS[key].lower()
            for key in score["missing"]
        )

        story += [
            spacer(2),
            P(
                f"Not measured: {names}. "
                "The overall score is worked out from the parts "
                "that could be measured.",
                "small",
            ),
        ]

    if counts["excluded_no_transcript"]:
        story.append(
            P(
                f"{counts['excluded_no_transcript']} answer(s) had "
                "no words captured and were left out of the score.",
                "small",
            )
        )

    # Question-by-question results
    story += heading("Question by question")

    per_answer = {
        item["order"]: item
        for item in score["per_answer"]
    }

    rows = []

    for question in data["questions"] or []:
        result = per_answer.get(question["order"], {})
        value = result.get("overall")

        rows.append(
            [
                str(question["order"]),
                question["text"],
                question["category"] or "—",
                RESULT_LABELS.get(result.get("status"), "—"),
                (
                    colored(
                        pdf.score_text(value),
                        tone(value),
                    )
                    if value is not None
                    else "—"
                ),
            ]
        )

    story.append(
        grid(
            [
                "#",
                "Question",
                "Topic",
                "Result",
                "Score",
            ],
            rows,
            [
                8 * mm,
                WIDTH - 8 * mm - 32 * mm - 30 * mm - 16 * mm,
                32 * mm,
                30 * mm,
                16 * mm,
            ],
            [
                "LEFT",
                "LEFT",
                "LEFT",
                "LEFT",
                "RIGHT",
            ],
        )
    )

    # Speech and presence measurements
    speech = _speech_rows(data["speech_summary"])

    if speech:
        story += heading("Speech and presence")

        story.append(
            key_values(
                speech,
                label_width=48 * mm,
            )
        )

    # Audience-specific feedback
    if audience == "candidate":
        story.append(
            together(
                heading("Written feedback")
                + _feedback(data["feedback"])
            )
        )

    else:
        story += heading("Written feedback")

        story.append(
            P(
                "Written feedback is coaching for the candidate "
                "and is shown only to them. This report has the "
                "scores and measurements.",
                "small",
            )
        )

    # Footer
    recipient = (
        name
        if audience == "candidate"
        else "the recruiter who owns this template"
    )

    footer = (
        f"Confidential: prepared for {recipient}. "
        f"Generated {pdf.when(now, with_time=True)}."
    )

    return pdf.build_pdf(
        story,
        title="Interview report",
        subject=f"Interview report for {name}",
        footer=footer,
    )
