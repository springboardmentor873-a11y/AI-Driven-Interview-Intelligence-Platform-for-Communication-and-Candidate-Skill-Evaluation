import textwrap
from typing import Dict, Any, List, Tuple


def _pdf_escape(text: str) -> str:
    """Escapes text for safe inclusion inside PDF literal strings (Latin-1 safe)."""
    safe = (text or "").encode("latin-1", "replace").decode("latin-1")
    return safe.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _wrap(text: str, width: int = 86) -> List[str]:
    cleaned = " ".join((text or "").split())
    if not cleaned:
        return []
    return textwrap.wrap(cleaned, width=width) or [cleaned]


class PDFReportService:
    """
    Lightweight, zero-dependency PDF 1.4 report generator for SmartHire AI.
    Produces clean, multi-page downloadable interview assessment reports with
    vector banners, score indicators, and full structured breakdowns.
    """

    PAGE_W = 612  # US Letter width (pts)
    PAGE_H = 792  # US Letter height (pts)
    MARGIN_L = 48
    MARGIN_R = 48
    TOP_Y = 744
    BOTTOM_Y = 56

    @classmethod
    def generate_assessment_pdf(cls, report: Dict[str, Any]) -> bytes:
        pages_cmds: List[List[str]] = [[]]
        y = cls.TOP_Y

        def cur() -> List[str]:
            return pages_cmds[-1]

        def ensure_space(needed: float) -> None:
            nonlocal y
            if y - needed < cls.BOTTOM_Y:
                pages_cmds.append([])
                y = cls.TOP_Y

        def draw_text(x: float, yy: float, txt: str, size: int = 10, bold: bool = False, rgb: Tuple[float, float, float] = (0.06, 0.09, 0.16)):
            font = "/F2" if bold else "/F1"
            r, g, b = rgb
            cur().append(f"{r:.3f} {g:.3f} {b:.3f} rg BT {font} {size} Tf {x:.1f} {yy:.1f} Td ({_pdf_escape(txt)}) Tj ET")

        def draw_rect(x: float, yy: float, w: float, h: float, fill_rgb: Tuple[float, float, float]):
            r, g, b = fill_rgb
            cur().append(f"{r:.3f} {g:.3f} {b:.3f} rg {x:.1f} {yy:.1f} {w:.1f} {h:.1f} re f")

        def section_header(title: str):
            nonlocal y
            ensure_space(34)
            y -= 8
            draw_rect(cls.MARGIN_L, y - 3, 4, 15, (0.145, 0.388, 0.922))
            draw_text(cls.MARGIN_L + 10, y, title.upper(), size=10, bold=True, rgb=(0.145, 0.388, 0.922))
            y -= 10
            draw_rect(cls.MARGIN_L, y, cls.PAGE_W - cls.MARGIN_L - cls.MARGIN_R, 0.7, (0.886, 0.910, 0.941))
            y -= 14

        def bullet_lines(items: List[str], color=(0.06, 0.09, 0.16)):
            nonlocal y
            for item in items:
                lines = _wrap(item, width=84)
                for idx, line in enumerate(lines):
                    ensure_space(14)
                    prefix = "- " if idx == 0 else "  "
                    draw_text(cls.MARGIN_L + 6, y, prefix + line, size=9, bold=False, rgb=color)
                    y -= 13
            y -= 4

        def score_bar(label: str, score: float, extra: str = ""):
            nonlocal y
            ensure_space(22)
            draw_text(cls.MARGIN_L + 4, y, label, size=9, bold=True)
            val_txt = f"{round(float(score), 1)}/100" + (f"  {extra}" if extra else "")
            draw_text(cls.MARGIN_L + 200, y, val_txt, size=9, bold=False, rgb=(0.392, 0.455, 0.545))
            bar_x = cls.MARGIN_L + 330
            bar_w = 180
            draw_rect(bar_x, y - 1, bar_w, 8, (0.91, 0.93, 0.96))
            fill_w = max(0.0, min(bar_w, (float(score) / 100.0) * bar_w))
            bar_color = (0.063, 0.725, 0.506) if score >= 75 else ((0.145, 0.388, 0.922) if score >= 55 else (0.961, 0.620, 0.043))
            draw_rect(bar_x, y - 1, fill_w, 8, bar_color)
            y -= 17

        # Header Banner
        draw_rect(0, cls.PAGE_H - 92, cls.PAGE_W, 92, (0.145, 0.388, 0.922))
        draw_text(cls.MARGIN_L, cls.PAGE_H - 38, "SmartHire AI", size=18, bold=True, rgb=(1, 1, 1))
        draw_text(cls.MARGIN_L, cls.PAGE_H - 58, "Interview Performance & Assessment Report", size=12, bold=False, rgb=(0.86, 0.92, 1.0))

        overall = float(report.get("overall_score") or 0.0)
        pillars = report.get("weighted_pillars") or {}
        if pillars.get("overall_weighted_score") is not None:
            overall = float(pillars["overall_weighted_score"])

        def _rating_label(score: float) -> str:
            if score >= 90:
                return "Excellent"
            if score >= 75:
                return "Good"
            if score >= 60:
                return "Average"
            if score >= 40:
                return "Needs Improvement"
            return "Poor"

        tier = pillars.get("performance_rating") or _rating_label(overall)
        draw_rect(cls.PAGE_W - cls.MARGIN_R - 118, cls.PAGE_H - 76, 118, 56, (1, 1, 1))
        draw_text(cls.PAGE_W - cls.MARGIN_R - 104, cls.PAGE_H - 42, f"{round(overall, 1)}", size=20, bold=True, rgb=(0.145, 0.388, 0.922))
        draw_text(cls.PAGE_W - cls.MARGIN_R - 50, cls.PAGE_H - 42, "/100", size=9, bold=False, rgb=(0.39, 0.45, 0.55))
        draw_text(cls.PAGE_W - cls.MARGIN_R - 104, cls.PAGE_H - 64, tier[:18], size=9, bold=True, rgb=(0.06, 0.09, 0.16))

        y = cls.PAGE_H - 116

        # 1. Candidate & Interview Details
        section_header("Candidate & Interview Details")
        cand_name = report.get("candidate_name", "Candidate")
        cand_email = report.get("candidate_email", "")
        role_title = report.get("role_title", "N/A")
        category = str(report.get("interview_type") or "mixed").replace("_", " ").title()
        difficulty = report.get("difficulty", "Medium")
        status_val = str(report.get("status", "completed")).title()
        completed_at = str(report.get("completed_at") or "N/A")[:19].replace("T", " ")
        session_id = report.get("session_id", "")

        draw_text(cls.MARGIN_L + 4, y, f"Candidate: {cand_name}" + (f" ({cand_email})" if cand_email else ""), size=9, bold=True)
        draw_text(cls.MARGIN_L + 300, y, f"Role: {role_title}", size=9, bold=True)
        y -= 14
        draw_text(cls.MARGIN_L + 4, y, f"Category: {category}", size=9, rgb=(0.39, 0.45, 0.55))
        draw_text(cls.MARGIN_L + 150, y, f"Difficulty: {difficulty}", size=9, rgb=(0.39, 0.45, 0.55))
        draw_text(cls.MARGIN_L + 300, y, f"Date & Time: {completed_at}", size=9, rgb=(0.39, 0.45, 0.55))
        y -= 13
        draw_text(cls.MARGIN_L + 4, y, f"Status: {status_val}  |  Rating: {tier}  |  Session ID: {session_id}", size=8, rgb=(0.45, 0.50, 0.58))
        y -= 16

        # 1b. Weighted 4-Pillar Score Summary (30 / 25 / 30 / 15)
        if pillars:
            section_header("Weighted Performance Summary (30 / 25 / 30 / 15)")
            score_bar("Communication Score", float(pillars.get("communication_score", 0.0)), "(30% weight)")
            score_bar("Confidence Score", float(pillars.get("confidence_score", 0.0)), "(25% weight)")
            score_bar("Technical Relevance Score", float(pillars.get("technical_relevance_score", 0.0)), "(30% weight)")
            score_bar("Professionalism Score", float(pillars.get("professionalism_score", 0.0)), "(15% weight)")
            score_bar("Overall Weighted Score", overall, f"({tier})")

        # 2. Category-wise Evaluation Scores
        metrics = report.get("metrics") or {}
        evaluation = metrics.get("evaluation") or {}
        cat_scores = evaluation.get("category_scores") or {}
        weights = evaluation.get("scoring_weights") or {}

        section_header("Category-Wise Performance Scores")
        if cat_scores:
            cat_labels = [
                ("answer_relevance", "Answer Relevance"),
                ("keyword_skill_match", "Keyword & Skill Match"),
                ("answer_completeness", "Answer Completeness"),
                ("communication_clarity", "Communication Clarity"),
                ("speech_pace", "Speech Pace (WPM)"),
                ("filler_word_control", "Filler-Word Control"),
            ]
            for key, label in cat_labels:
                wt_pct = f"({int(round(float(weights.get(key, 0)) * 100))}% wt)" if key in weights else ""
                score_bar(label, float(cat_scores.get(key, 0.0)), wt_pct)
            if evaluation.get("ai_feedback"):
                y -= 4
                for ln in _wrap(evaluation["ai_feedback"], width=86):
                    ensure_space(13)
                    draw_text(cls.MARGIN_L + 4, y, ln, size=9, rgb=(0.2, 0.25, 0.33))
                    y -= 12
        else:
            draw_text(cls.MARGIN_L + 4, y, "No category evaluation data available yet.", size=9, rgb=(0.45, 0.50, 0.58))
            y -= 14

        # 3. Communication & Filler-Word Analysis
        section_header("Communication & Filler-Word Analysis")
        wpm = metrics.get("cadence_wpm", 0.0)
        clarity = metrics.get("clarity_score", 0.0)
        star = metrics.get("star_score", 0.0)
        fw = metrics.get("filler_analysis") or {}
        draw_text(
            cls.MARGIN_L + 4, y,
            f"Speaking Cadence: {round(float(wpm or 0), 1)} WPM  |  Clarity: {round(float(clarity or 0), 1)}%  |  STAR Score: {round(float(star or 0), 1)}%",
            size=9, bold=True,
        )
        y -= 15
        draw_text(
            cls.MARGIN_L + 4, y,
            f"Filler Words: {fw.get('total_filler_words', metrics.get('filler_words_count', 0))} total  |  "
            f"Rate: {fw.get('filler_percentage', 0.0)}%  |  Words Analyzed: {fw.get('total_words', 0)}",
            size=9, rgb=(0.2, 0.25, 0.33),
        )
        y -= 14
        top_fillers = fw.get("most_frequent_fillers") or []
        if top_fillers:
            top_str = ", ".join(f"{f['word']} ({f['count']}x)" for f in top_fillers[:6])
            draw_text(cls.MARGIN_L + 4, y, f"Most Frequent Fillers: {top_str}", size=9, rgb=(0.39, 0.45, 0.55))
            y -= 14

        # 4. Optional Eye-Contact Analysis (0% Weight)
        eye = metrics.get("eye_contact_analysis")
        if eye and eye.get("consent_granted"):
            section_header("Eye-Contact Analysis (Optional - 0% Score Weight)")
            draw_text(
                cls.MARGIN_L + 4, y,
                f"Eye Contact: {eye.get('eye_contact_percentage', 0.0)}%  |  "
                f"At Camera: {eye.get('looking_at_camera_seconds', 0.0)}s  |  "
                f"Looking Away: {eye.get('looking_away_seconds', 0.0)}s  |  "
                f"Glances Away: {eye.get('looking_away_count', 0)}",
                size=9, rgb=(0.2, 0.25, 0.33),
            )
            y -= 14
            for ln in _wrap(eye.get("privacy_note", ""), width=86):
                ensure_space(12)
                draw_text(cls.MARGIN_L + 4, y, ln, size=8, rgb=(0.45, 0.50, 0.58))
                y -= 11

        # 5. Strengths & Weaknesses
        section_header("Key Strengths")
        bullet_lines(evaluation.get("strengths") or report.get("strengths") or ["Consistent effort across interview questions."])

        section_header("Areas Requiring Improvement")
        bullet_lines(evaluation.get("weaknesses") or report.get("improvements") or ["Continue practicing concise STAR storytelling."])

        # 6. Actionable AI Recommendations
        section_header("AI Improvement Recommendations")
        bullet_lines(evaluation.get("recommendations") or report.get("recommendations") or ["Review technical trade-offs and quantify impact metrics."])

        # 7. Recommended Practice Topics
        practice_topics = report.get("recommended_practice_topics") or []
        if practice_topics:
            section_header("Recommended Practice Topics")
            bullet_lines(practice_topics)

        # 8. Interview Questions & Answers
        q_list = report.get("questions_evaluated") or []
        if q_list:
            section_header("Interview Questions & Answers")
            for idx, q in enumerate(q_list, start=1):
                ensure_space(48)
                q_cat = q.get("category", "General")
                q_score = q.get("score", 0.0)
                draw_text(cls.MARGIN_L + 4, y, f"Q{idx} ({q_cat}) - Score: {round(float(q_score or 0), 1)}/100", size=9, bold=True, rgb=(0.145, 0.388, 0.922))
                y -= 12
                for ln in _wrap(q.get("question_text", ""), width=86):
                    ensure_space(12)
                    draw_text(cls.MARGIN_L + 4, y, ln, size=9, bold=True)
                    y -= 12
                ans_txt = (q.get("transcript") or "").strip() or "(No response recorded)"
                for ln in _wrap(f"Answer: {ans_txt}", width=86):
                    ensure_space(11)
                    draw_text(cls.MARGIN_L + 8, y, ln, size=8, rgb=(0.25, 0.30, 0.38))
                    y -= 11
                if q.get("ai_feedback"):
                    for ln in _wrap(f"Feedback: {q['ai_feedback']}", width=86):
                        ensure_space(11)
                        draw_text(cls.MARGIN_L + 8, y, ln, size=8, rgb=(0.06, 0.45, 0.28))
                        y -= 11
                y -= 6

        # Footer on every page
        total_pages = len(pages_cmds)
        for p_idx, cmds in enumerate(pages_cmds):
            cmds.append(f"0.886 0.910 0.941 rg {cls.MARGIN_L} 38 {cls.PAGE_W - cls.MARGIN_L - cls.MARGIN_R} 0.6 re f")
            footer_left = "Generated by SmartHire AI  |  Transparent Evaluation Report"
            footer_right = f"Page {p_idx + 1} of {total_pages}"
            cmds.append(f"0.45 0.50 0.58 rg BT /F1 8 Tf {cls.MARGIN_L} 25 Td ({_pdf_escape(footer_left)}) Tj ET")
            cmds.append(f"0.45 0.50 0.58 rg BT /F1 8 Tf {cls.PAGE_W - cls.MARGIN_R - 60} 25 Td ({_pdf_escape(footer_right)}) Tj ET")

        # Assemble valid PDF 1.4 object graph
        objects: List[bytes] = []

        def add_obj(body: bytes) -> int:
            objects.append(body)
            return len(objects)

        catalog_id = add_obj(b"")  # placeholder 1
        pages_id = add_obj(b"")    # placeholder 2
        font1_id = add_obj(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
        font2_id = add_obj(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>")

        page_ids: List[int] = []
        for cmds in pages_cmds:
            stream_bytes = ("\n".join(cmds)).encode("latin-1", "replace")
            content_obj = (
                f"<< /Length {len(stream_bytes)} >>\nstream\n".encode("ascii")
                + stream_bytes
                + b"\nendstream"
            )
            content_id = add_obj(content_obj)
            page_obj = (
                f"<< /Type /Page /Parent {pages_id} 0 R "
                f"/MediaBox [0 0 {cls.PAGE_W} {cls.PAGE_H}] "
                f"/Resources << /Font << /F1 {font1_id} 0 R /F2 {font2_id} 0 R >> >> "
                f"/Contents {content_id} 0 R >>"
            ).encode("ascii")
            page_ids.append(add_obj(page_obj))

        kids_ref = " ".join(f"{pid} 0 R" for pid in page_ids)
        objects[pages_id - 1] = f"<< /Type /Pages /Kids [{kids_ref}] /Count {len(page_ids)} >>".encode("ascii")
        objects[catalog_id - 1] = f"<< /Type /Catalog /Pages {pages_id} 0 R >>".encode("ascii")

        out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
        offsets: List[int] = [0]
        for idx, obj in enumerate(objects, start=1):
            offsets.append(len(out))
            out.extend(f"{idx} 0 obj\n".encode("ascii"))
            out.extend(obj)
            out.extend(b"\nendobj\n")

        xref_pos = len(out)
        out.extend(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
        out.extend(b"0000000000 65535 f \n")
        for off in offsets[1:]:
            out.extend(f"{off:010d} 00000 n \n".encode("ascii"))

        out.extend(
            f"trailer\n<< /Size {len(objects) + 1} /Root {catalog_id} 0 R >>\n"
            f"startxref\n{xref_pos}\n%%EOF\n".encode("ascii")
        )
        return bytes(out)
