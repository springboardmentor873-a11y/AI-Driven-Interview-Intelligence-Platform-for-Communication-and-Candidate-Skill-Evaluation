from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    HRFlowable,
)


def safe_text(value):
    return escape(str(value if value is not None else "—"))


def format_date(value):
    if not value:
        return "—"
    return value.strftime("%d %b %Y, %I:%M %p")


def generate_report_pdf(candidate, posting, attempt, report, answers=None):
    """Generate a downloadable PDF from an existing saved assessment."""

    buffer = BytesIO()

    document = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=18 * mm,
        leftMargin=18 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
        title=f"Assessment Report - {posting.title}",
        author="SmartHire AI",
    )

    styles = getSampleStyleSheet()

    styles.add(ParagraphStyle(
        name="ReportTitle",
        parent=styles["Title"],
        fontSize=21,
        leading=26,
        alignment=TA_CENTER,
        textColor=colors.HexColor("#173B68"),
        spaceAfter=8,
    ))

    styles.add(ParagraphStyle(
        name="SectionHeading",
        parent=styles["Heading2"],
        fontSize=13,
        leading=17,
        textColor=colors.HexColor("#173B68"),
        spaceBefore=14,
        spaceAfter=7,
    ))

    styles.add(ParagraphStyle(
        name="ReportBody",
        parent=styles["BodyText"],
        fontSize=9,
        leading=13,
        spaceAfter=4,
    ))

    styles.add(ParagraphStyle(
        name="SmallCell",
        parent=styles["BodyText"],
        fontSize=8,
        leading=11,
    ))

    story = []

    story.append(Paragraph("SmartHire AI", styles["ReportTitle"]))
    story.append(Paragraph(
        "INTERVIEW ASSESSMENT REPORT",
        ParagraphStyle(
            name="Subtitle",
            parent=styles["Normal"],
            alignment=TA_CENTER,
            fontSize=10,
            textColor=colors.HexColor("#64748B"),
        ),
    ))
    story.append(Spacer(1, 12))
    story.append(HRFlowable(
        width="100%",
        thickness=1,
        color=colors.HexColor("#CBD5E1"),
    ))

    story.append(Paragraph("Candidate Information", styles["SectionHeading"]))

    candidate_data = [
        ["Candidate", safe_text(candidate.full_name)],
        ["Email", safe_text(candidate.email)],
        ["Candidate ID", str(candidate.id)],
        ["Interview", safe_text(posting.title)],
        ["Attempt ID", str(attempt.id)],
        ["Completed At", format_date(attempt.completed_at)],
        ["Report Generated", format_date(report.generated_at)],
    ]

    info_table = Table(candidate_data, colWidths=[42 * mm, 125 * mm])
    info_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#EFF4FA")),
        ("TEXTCOLOR", (0, 0), (0, -1), colors.HexColor("#173B68")),
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#DCE3EC")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
    ]))
    story.append(info_table)

    story.append(Paragraph("Overall Performance", styles["SectionHeading"]))

    score_data = [
        [
            Paragraph("<b>Score</b>", styles["ReportBody"]),
            Paragraph("<b>Maximum Score</b>", styles["ReportBody"]),
            Paragraph("<b>Percentage</b>", styles["ReportBody"]),
        ],
        [
            str(report.score),
            str(report.max_score),
            f"{report.percentage:.1f}%",
        ],
    ]

    score_table = Table(
        score_data,
        colWidths=[55 * mm, 55 * mm, 57 * mm],
    )
    score_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#EFF4FA")),
        ("BACKGROUND", (0, 1), (-1, 1), colors.HexColor("#F8FAFC")),
        ("TEXTCOLOR", (0, 1), (-1, 1), colors.HexColor("#173B68")),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#DCE3EC")),
        ("FONTSIZE", (0, 1), (-1, 1), 15),
        ("FONTNAME", (0, 1), (-1, 1), "Helvetica-Bold"),
        ("TOPPADDING", (0, 0), (-1, -1), 10),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
    ]))
    story.append(score_table)

    story.append(Paragraph("Assessment Summary", styles["SectionHeading"]))
    story.append(Paragraph(
        safe_text(report.summary),
        styles["ReportBody"],
    ))

    story.append(Paragraph("Question-wise Evaluation", styles["SectionHeading"]))

    question_results = report.question_results or []

    answer_by_question = {
        answer.question_index: answer
        for answer in (answers or [])
    }

    for index, result in enumerate(question_results, start=1):
        story.append(Paragraph(
            f"<b>Question {index}</b> "
            f"— Score: {safe_text(result.get('score', 0))}/"
            f"{safe_text(result.get('max_score', 10))}",
            styles["ReportBody"],
        ))

        story.append(Paragraph(
            f"<b>Question:</b> {safe_text(result.get('question'))}",
            styles["ReportBody"],
        ))

        question_index = result.get("question_index", index - 1)
        answer_record = answer_by_question.get(question_index)

        answer_metrics = (
            answer_record.speech_metrics
            if answer_record is not None
            and isinstance(answer_record.speech_metrics, dict)
            else {}
        )

        eye_tracking = answer_metrics.get("eye_tracking")

        if isinstance(eye_tracking, dict):
            story.append(Paragraph(
                f"<b>Estimated Eye Contact:</b> "
                f"{safe_text(eye_tracking.get('eye_contact_percentage'))}%"
                f" &nbsp; | &nbsp; "
                f"<b>Left:</b> {safe_text(eye_tracking.get('looking_left_percentage'))}%"
                f" &nbsp; | &nbsp; "
                f"<b>Right:</b> {safe_text(eye_tracking.get('looking_right_percentage'))}%"
                f" &nbsp; | &nbsp; "
                f"<b>Up:</b> {safe_text(eye_tracking.get('looking_up_percentage'))}%"
                f" &nbsp; | &nbsp; "
                f"<b>Down:</b> {safe_text(eye_tracking.get('looking_down_percentage'))}%",
                styles["ReportBody"],
            ))

            story.append(Paragraph(
                "<i>Camera-based estimates; not a validated measure of attention.</i>",
                styles["SmallCell"],
            ))
        snapshot_questions = posting.questions_snapshot or []
        suggested_answer = result.get("suggested_answer", "")

        if (
            not suggested_answer
            and isinstance(question_index, int)
            and 0 <= question_index < len(snapshot_questions)
        ):
            suggested_answer = snapshot_questions[question_index].get(
                "suggested_answer", ""
            )

        story.append(Paragraph(
            f"<b>AI-Suggested Answer:</b> {safe_text(suggested_answer or 'Not available')}",
            styles["ReportBody"],
        ))

        story.append(Paragraph(
            f"<b>Your Answer:</b> {safe_text(result.get('candidate_answer'))}",
            styles["ReportBody"],
        ))

        story.append(Paragraph(
            f"<b>Feedback:</b> {safe_text(result.get('feedback'))}",
            styles["ReportBody"],
        ))

        story.append(Spacer(1, 6))

    def add_list_section(heading, items):
        story.append(Paragraph(heading, styles["SectionHeading"]))

        if not items:
            story.append(Paragraph("No information available.", styles["ReportBody"]))
            return

        for item in items:
            story.append(Paragraph(
                f"&bull; {safe_text(item)}",
                styles["ReportBody"],
            ))

    add_list_section("Strengths", report.strengths or [])
    add_list_section("Areas for Improvement", report.improvement_areas or [])

    story.append(Spacer(1, 18))
    story.append(HRFlowable(
        width="100%",
        thickness=0.5,
        color=colors.HexColor("#CBD5E1"),
    ))
    story.append(Spacer(1, 6))
    story.append(Paragraph(
        "Generated by SmartHire AI. This report is intended for interview "
        "assessment and candidate development.",
        ParagraphStyle(
            name="FooterText",
            parent=styles["Normal"],
            fontSize=8,
            alignment=TA_CENTER,
            textColor=colors.HexColor("#64748B"),
        ),
    ))

    document.build(story)
    buffer.seek(0)

    return buffer

