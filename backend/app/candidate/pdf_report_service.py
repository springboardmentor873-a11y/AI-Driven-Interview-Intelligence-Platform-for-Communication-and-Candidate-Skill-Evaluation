"""Professional A4 PDF assessment report generator using ReportLab."""

from __future__ import annotations

import io
import re
from datetime import datetime
from typing import Any
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    HRFlowable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from app.candidate.models import InterviewSession

PILLAR_META = (
    ("communication", "Communication", 30),
    ("confidence", "Confidence", 25),
    ("technical_relevance", "Technical Relevance", 30),
    ("professionalism", "Professionalism", 15),
)

_EXPRESSION_LABELS = {
    "attentive_neutral": "Attentive neutral",
    "smiling_engaged": "Smiling / engaged",
    "focused_brow_furrow": "Focused concentration",
    "speaking_active": "Active speaking",
    "looking_away_or_distracted": "Looking away from camera",
}


def build_safe_report_filename(job_role: str | None, created_at: datetime | None) -> str:
    """Return an ASCII header-safe PDF filename with no internal IDs."""
    raw_role = (job_role or "interview").lower()
    role_slug = re.sub(r"[^a-z0-9]+", "-", raw_role).strip("-")[:48] or "interview"
    date_part = (created_at or datetime.utcnow()).strftime("%Y-%m-%d")
    return f"smarthire-{role_slug}-assessment-{date_part}.pdf"


def _p(text: Any, style: ParagraphStyle) -> Paragraph:
    safe_text = escape(str(text if text is not None else "")).replace("\n", "<br/>")
    return Paragraph(safe_text, style)


def _has_response_content(resp: dict[str, Any] | None) -> bool:
    if not resp:
        return False
    return bool(
        (resp.get("answer") or "").strip()
        or (resp.get("audio_transcript") or "").strip()
    )


def _rubric_label(score: int | float | None) -> str:
    if score is None:
        return "Not assessed"
    val = float(score)
    if val >= 90:
        return "Excellent"
    if val >= 75:
        return "Good"
    if val >= 60:
        return "Average"
    if val >= 40:
        return "Needs Improvement"
    return "Poor"


def _format_duration(seconds: int | None) -> str:
    secs = max(0, int(seconds or 0))
    mins, rem = divmod(secs, 60)
    return f"{mins}m {rem}s"


def _format_evaluation_origin(ev: dict[str, Any] | None) -> str:
    if not ev or ev.get("status") == "failed":
        return "Evaluation pending"
    if ev.get("ai_provider") == "rule_based_fallback":
        return "Rule-based baseline evaluation"
    return "AI-assisted structured evaluation"


def _format_expression(expr: str | None) -> str:
    if not expr:
        return "Unavailable"
    return _EXPRESSION_LABELS.get(expr, str(expr).replace("_", " ").capitalize())


def generate_assessment_pdf(
    session: InterviewSession,
    candidate_name: str | None = None,
) -> bytes:
    """Compile stored InterviewSession evaluation data into a clean multi-page A4 PDF."""
    buf = io.BytesIO()
    page_w, _page_h = A4
    margin_lr = 16 * mm
    usable_w = page_w - 2 * margin_lr

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "SHTitle",
        parent=styles["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=17,
        leading=21,
        textColor=colors.HexColor("#0F172A"),
        spaceAfter=2,
    )
    subtitle_style = ParagraphStyle(
        "SHSubtitle",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9.5,
        leading=13,
        textColor=colors.HexColor("#475569"),
        spaceAfter=8,
    )
    eyebrow_style = ParagraphStyle(
        "SHEyebrow",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=8,
        leading=10,
        textColor=colors.HexColor("#4F46E5"),
        spaceAfter=2,
    )
    h2_style = ParagraphStyle(
        "SHH2",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=11.5,
        leading=15,
        textColor=colors.HexColor("#0F172A"),
        spaceBefore=10,
        spaceAfter=4,
    )
    body_style = ParagraphStyle(
        "SHBody",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9,
        leading=13,
        textColor=colors.HexColor("#1E293B"),
        wordWrap="CJK",
    )
    muted_style = ParagraphStyle(
        "SHMuted",
        parent=body_style,
        fontSize=8.2,
        leading=11.5,
        textColor=colors.HexColor("#475569"),
    )
    label_style = ParagraphStyle(
        "SHLabel",
        parent=body_style,
        fontName="Helvetica-Bold",
        fontSize=8.5,
        leading=11.5,
        textColor=colors.HexColor("#334155"),
    )
    table_header_style = ParagraphStyle(
        "SHTableHeader",
        parent=label_style,
        fontSize=8,
        textColor=colors.HexColor("#0F172A"),
    )

    display_role = session.job_role or "Software Engineer"
    display_candidate = (candidate_name or "Candidate").strip() or "Candidate"
    date_str = (session.submitted_at or session.created_at or datetime.utcnow()).strftime(
        "%B %d, %Y"
    )

    def _draw_chrome(canvas: Any, doc: Any) -> None:
        canvas.saveState()
        # Subtle top header band on page 2+
        if doc.page > 1:
            canvas.setFont("Helvetica-Bold", 8)
            canvas.setFillColor(colors.HexColor("#475569"))
            canvas.drawString(
                margin_lr, A4[1] - 11 * mm, "SmartHire AI — Interview Assessment Report"
            )
            canvas.setFont("Helvetica", 8)
            canvas.drawRightString(
                page_w - margin_lr,
                A4[1] - 11 * mm,
                f"{display_role} ({session.category})",
            )
            canvas.setStrokeColor(colors.HexColor("#E2E8F0"))
            canvas.line(margin_lr, A4[1] - 13 * mm, page_w - margin_lr, A4[1] - 13 * mm)

        # Clean footer with page numbers on every page
        canvas.setStrokeColor(colors.HexColor("#E2E8F0"))
        canvas.line(margin_lr, 14 * mm, page_w - margin_lr, 14 * mm)
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(colors.HexColor("#64748B"))
        canvas.drawString(
            margin_lr,
            9.5 * mm,
            "SmartHire AI Candidate Assessment Summary · Confidential Preparation Record",
        )
        canvas.drawRightString(page_w - margin_lr, 9.5 * mm, f"Page {doc.page}")
        canvas.restoreState()

    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=margin_lr,
        rightMargin=margin_lr,
        topMargin=18 * mm,
        bottomMargin=19 * mm,
        title=f"SmartHire AI — {display_role} Assessment",
        author="SmartHire AI",
    )

    story: list[Any] = []
    evaluation = session.evaluation or {}
    questions_list = session.questions or []
    responses_list = session.responses or []
    eval_questions = evaluation.get("question_evaluations") or []
    speech = session.speech_metrics or None
    vision = session.vision_metrics or None
    breakdown = evaluation.get("scoring_breakdown") or {}
    monitoring_feedback = evaluation.get("monitoring_feedback") or {}
    is_degraded_vision = (vision or {}).get("analysis_engine") == "opencv_haar_fallback"

    answered_count = sum(1 for r in responses_list if _has_response_content(r))
    is_zero_answer = answered_count == 0
    overall_score = session.score if session.score is not None else evaluation.get("overall_score")

    if is_zero_answer:
        rating_label = "Not assessed (No answers submitted)"
    elif session.evaluation_status == "failed":
        rating_label = "Feedback pending retry"
    else:
        rating_label = evaluation.get("rating_label") or _rubric_label(overall_score)

    raw_pillars = evaluation.get("pillar_scores") or {
        "communication": evaluation.get("communication_and_clarity"),
        "confidence": None,
        "technical_relevance": evaluation.get("technical_proficiency"),
        "professionalism": evaluation.get("relevance_and_depth"),
    }
    nominal_weights = breakdown.get("nominal_weights") or {
        k: pct / 100.0 for k, _lbl, pct in PILLAR_META
    }
    avail_sum = sum(
        float(nominal_weights.get(k, pct / 100.0))
        for k, _lbl, pct in PILLAR_META
        if raw_pillars.get(k) is not None
    )
    weight_coverage = breakdown.get(
        "available_weight_coverage",
        0.0 if is_zero_answer else round(avail_sum, 4),
    )
    coverage_pct = round(float(weight_coverage or 0.0) * 100)
    is_complete = breakdown.get(
        "is_complete_assessment",
        (not is_zero_answer) and all(raw_pillars.get(k) is not None for k, _, _ in PILLAR_META),
    )
    effective_weights = breakdown.get("effective_weights") or {
        k: (
            round(float(nominal_weights.get(k, pct / 100.0)) / avail_sum, 4)
            if raw_pillars.get(k) is not None and avail_sum > 0
            else 0.0
        )
        for k, _lbl, pct in PILLAR_META
    }

    # --- Header Block ---
    story.append(_p("SMARTHIRE AI · CANDIDATE INTERVIEW ASSESSMENT REPORT", eyebrow_style))
    story.append(_p(f"{display_role} — Interview Assessment", title_style))
    story.append(
        _p(
            "Structured evaluation across technical relevance, communication, "
            "confidence, and professionalism.",
            subtitle_style,
        )
    )
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#CBD5E1")))
    story.append(Spacer(1, 7))

    # --- Candidate & Session Metadata Grid ---
    score_display = (
        f"{overall_score} / 100 ({rating_label})"
        if (not is_zero_answer and overall_score is not None)
        else rating_label
    )
    completeness_label = (
        "Not assessed"
        if is_zero_answer
        else (
            f"Complete Assessment ({coverage_pct}% weight coverage)"
            if is_complete
            else f"Incomplete Assessment ({coverage_pct}% weight coverage — weights renormalized)"
        )
    )
    dur_ans_txt = (
        f"{_format_duration(session.duration_seconds)} "
        f"({answered_count}/{session.question_count} answered)"
    )
    meta_rows = [
        [
            _p("Candidate", label_style),
            _p(display_candidate, body_style),
            _p("Interview Date", label_style),
            _p(date_str, body_style),
        ],
        [
            _p("Target Role", label_style),
            _p(display_role, body_style),
            _p("Track & Difficulty", label_style),
            _p(f"{session.category} · {session.difficulty}", body_style),
        ],
        [
            _p("Overall Assessment", label_style),
            _p(score_display, label_style),
            _p("Response Duration", label_style),
            _p(dur_ans_txt, body_style),
        ],
        [
            _p("Coverage Status", label_style),
            _p(completeness_label, body_style),
            _p("Assessment Method", label_style),
            _p(_format_evaluation_origin(evaluation), body_style),
        ],
    ]
    meta_table = Table(
        meta_rows,
        colWidths=[usable_w * 0.19, usable_w * 0.31, usable_w * 0.19, usable_w * 0.31],
        repeatRows=0,
    )
    meta_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F8FAFC")),
                ("BOX", (0, 0), (-1, -1), 0.6, colors.HexColor("#CBD5E1")),
                ("INNERGRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#E2E8F0")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(meta_table)
    story.append(Spacer(1, 8))

    # --- Executive Summary ---
    story.append(_p("Executive Assessment Summary", h2_style))
    default_summary = (
        evaluation.get("summary")
        or "No executive summary is currently available for this session."
    )
    summary_text = (
        "This interview was submitted without recorded responses, so no performance score "
        "was assigned. Complete another practice session with written or spoken responses "
        "to receive detailed feedback."
        if is_zero_answer
        else default_summary
    )
    story.append(_p(summary_text, body_style))

    # --- Four-Pillar Breakdown ---
    if not is_zero_answer:
        story.append(_p("Four-Pillar Score Breakdown", h2_style))
        pillar_rows: list[list[Any]] = [
            [
                _p("Competency Pillar", table_header_style),
                _p("Nominal Weight", table_header_style),
                _p("Effective Weight", table_header_style),
                _p("Score", table_header_style),
                _p("Status", table_header_style),
            ]
        ]
        for key, lbl, nom_pct in PILLAR_META:
            val = raw_pillars.get(key)
            eff = effective_weights.get(key, 0.0)
            eff_text = f"{round(float(eff) * 100)}%" if val is not None else "Excluded"
            score_text = f"{val} / 100" if val is not None else "Unavailable"
            unavail_txt = "Not measured (not treated as 0)"
            status_text = _rubric_label(val) if val is not None else unavail_txt
            pillar_rows.append(
                [
                    _p(lbl, label_style),
                    _p(f"{nom_pct}%", body_style),
                    _p(eff_text, body_style),
                    _p(score_text, label_style if val is not None else muted_style),
                    _p(status_text, muted_style),
                ]
            )
        pillar_tbl = Table(
            pillar_rows,
            colWidths=[
                usable_w * 0.27,
                usable_w * 0.14,
                usable_w * 0.16,
                usable_w * 0.16,
                usable_w * 0.27,
            ],
            repeatRows=1,
        )
        pillar_tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#EEF2FF")),
                    ("BOX", (0, 0), (-1, -1), 0.6, colors.HexColor("#CBD5E1")),
                    ("INNERGRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#E2E8F0")),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("TOPPADDING", (0, 0), (-1, -1), 5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                    ("LEFTPADDING", (0, 0), (-1, -1), 6),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ]
            )
        )
        story.append(pillar_tbl)
        calc_method = breakdown.get("calculation_method") or (
            "Weighted average computed strictly over available assessment pillars."
        )
        story.append(Spacer(1, 4))
        story.append(_p(f"Coverage Note: {calc_method}", muted_style))

        # --- Strengths, Improvement Areas, Recommendations ---
        strengths = evaluation.get("key_strengths") or []
        gaps = evaluation.get("key_gaps") or []
        topics = evaluation.get("recommended_topics") or []

        if strengths or gaps or topics:
            story.append(_p("Strengths, Improvement Areas & Recommendations", h2_style))
            if strengths:
                story.append(_p("Key Strengths", label_style))
                for item in strengths:
                    story.append(_p(f"• {item}", body_style))
                story.append(Spacer(1, 4))
            if gaps:
                story.append(_p("Opportunities for Improvement", label_style))
                for item in gaps:
                    story.append(_p(f"• {item}", body_style))
                story.append(Spacer(1, 4))
            if topics:
                story.append(_p("Personalized Preparation Recommendations", label_style))
                for item in topics:
                    story.append(_p(f"• {item}", body_style))

        # --- Communication & Presentation Observations ---
        story.append(_p("Communication & Presentation Observations", h2_style))
        speech_completed = (
            isinstance(speech, dict)
            and speech.get("status") == "completed"
            and (speech.get("transcribed_question_count") or 0) > 0
        )
        clarity_grammar_txt = (
            f"Clarity {speech.get('average_clarity_score')}/100 · "
            f"Grammar {speech.get('average_grammar_score')}/100"
            if speech_completed and speech.get("average_clarity_score") is not None
            else "Unavailable"
        )
        face_vis_txt = (
            f"{vision.get('face_visibility_percentage', 0)}% "
            f"({vision.get('valid_observation_frames', 0)}/{vision.get('total_frames', 0)} frames)"
            if isinstance(vision, dict) and (vision.get("total_frames") or 0) > 0
            else "Unavailable"
        )
        eye_txt = (
            f"{vision.get('eye_contact_percentage')}% "
            f"({_format_expression(vision.get('dominant_observable_expression'))})"
            if (
                isinstance(vision, dict)
                and not is_degraded_vision
                and vision.get("status") == "completed"
                and vision.get("eye_contact_percentage") is not None
            )
            else "Unavailable"
        )
        comm_rows = [
            [
                _p("Speaking Pace", label_style),
                _p(
                    f"{speech['average_wpm']} WPM"
                    if speech_completed and speech.get("average_wpm")
                    else "Unavailable",
                    body_style,
                ),
                _p("Filler Words", label_style),
                _p(
                    f"{speech.get('total_fillers', 0)} ({speech.get('filler_rate_percent', 0)}%)"
                    if speech_completed
                    else "Unavailable",
                    body_style,
                ),
            ],
            [
                _p("Clarity & Grammar", label_style),
                _p(clarity_grammar_txt, body_style),
                _p("Pronunciation", label_style),
                _p("Unavailable with current speech service", muted_style),
            ],
            [
                _p("Face Visibility", label_style),
                _p(face_vis_txt, body_style),
                _p("Eye-Contact Alignment", label_style),
                _p(eye_txt, body_style),
            ],
        ]
        comm_tbl = Table(
            comm_rows,
            colWidths=[usable_w * 0.19, usable_w * 0.31, usable_w * 0.19, usable_w * 0.31],
        )
        comm_tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F8FAFC")),
                    ("BOX", (0, 0), (-1, -1), 0.6, colors.HexColor("#CBD5E1")),
                    ("INNERGRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#E2E8F0")),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("TOPPADDING", (0, 0), (-1, -1), 5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                    ("LEFTPADDING", (0, 0), (-1, -1), 6),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ]
            )
        )
        story.append(comm_tbl)
        story.append(Spacer(1, 3))
        obs_note = monitoring_feedback.get("filler_word_observations")
        if obs_note:
            story.append(_p(f"Communication Note: {obs_note}", muted_style))
        story.append(
            _p(
                "Note: Optional camera indicators measure technical framing and gaze alignment "
                "only—they never infer psychological emotion, honesty, or personality.",
                muted_style,
            )
        )

    # --- Question-by-Question Feedback ---
    story.append(_p("Question-by-Question Feedback", h2_style))
    items = (
        eval_questions
        if eval_questions
        else (responses_list if responses_list else questions_list)
    )
    if not items:
        story.append(_p("No questions were recorded for this session.", muted_style))
    else:
        for idx, item in enumerate(items):
            q_meta = questions_list[idx] if idx < len(questions_list) else {}
            r_meta = responses_list[idx] if idx < len(responses_list) else {}
            q_text = (
                item.get("question")
                or q_meta.get("question_text")
                or q_meta.get("question")
                or f"Question {idx + 1}"
            )
            typed = (
                item.get("submitted_answer")
                if item.get("submitted_answer") is not None
                else r_meta.get("answer") or ""
            ).strip()
            spoken = (
                item.get("audio_transcript")
                if item.get("audio_transcript") is not None
                else r_meta.get("audio_transcript") or ""
            ).strip()
            is_ans = bool(typed or spoken)
            q_score = item.get("score")
            recorded_txt = f"{q_score}/10" if q_score is not None else "Recorded"
            score_txt = (
                "Not assessed"
                if is_zero_answer
                else ("Unanswered" if not is_ans else recorded_txt)
            )

            rows: list[list[Any]] = [
                [
                    _p(f"Question {idx + 1}: {q_text}", label_style),
                    _p(f"Score: {score_txt}", label_style),
                ],
                [
                    _p(f"Typed Answer: {typed or '(No typed response)'}", body_style),
                    _p("", body_style),
                ],
                [
                    _p(f"Spoken Transcript: {spoken or '(No spoken recording)'}", body_style),
                    _p("", body_style),
                ],
            ]
            if item.get("what_went_well"):
                rows.append(
                    [
                        _p(f"Strengths: {item.get('what_went_well')}", muted_style),
                        _p("", muted_style),
                    ]
                )
            if item.get("areas_for_improvement"):
                imp_text = item.get("areas_for_improvement")
                rows.append(
                    [
                        _p(f"Improvement Suggestions: {imp_text}", muted_style),
                        _p("", muted_style),
                    ]
                )
            sample_ans = item.get("sample_strong_answer") or q_meta.get("sample_strong_answer")
            if sample_ans:
                rows.append(
                    [
                        _p(f"Benchmark Approach: {sample_ans}", muted_style),
                        _p("", muted_style),
                    ]
                )

            q_tbl = Table(rows, colWidths=[usable_w * 0.78, usable_w * 0.22], splitByRow=1)
            style_cmds = [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#F1F5F9")),
                ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("INNERGRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#E2E8F0")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ]
            for r_idx in range(1, len(rows)):
                style_cmds.append(("SPAN", (0, r_idx), (1, r_idx)))
            q_tbl.setStyle(TableStyle(style_cmds))
            story.append(q_tbl)
            story.append(Spacer(1, 7))

    doc.build(story, onFirstPage=_draw_chrome, onLaterPages=_draw_chrome)
    return buf.getvalue()
