from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Image as RLImage, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from .rubric import WEIGHTS

_LOGO_PATH = Path(__file__).resolve().parent / "assets" / "smarthire-logo-light.png"


def _esc(val) -> str:
    return escape(str(val or ""))


def _draw_footer(canvas, doc):
    canvas.saveState()
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(colors.grey)
    canvas.drawString(20 * mm, 12 * mm, "SmartHire AI — Practice Assessment Report (Decision-Support Only)")
    canvas.drawRightString(A4[0] - 20 * mm, 12 * mm, f"Page {doc.page}")
    canvas.restoreState()


def interview_pdf(user, iv, ev) -> bytes:
    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=20 * mm,
        rightMargin=20 * mm,
        topMargin=18 * mm,
        bottomMargin=20 * mm,
        title=f"SmartHire AI report #{iv.id}",
    )
    st = getSampleStyleSheet()
    S = []
    if _LOGO_PATH.exists():
        S.append(RLImage(str(_LOGO_PATH), width=48 * mm, height=12.3 * mm, hAlign="LEFT"))
        S.append(Spacer(1, 6))
    S += [
        Paragraph("Interview Assessment Report", st["Title"]),
        Paragraph(
            f"Candidate: {_esc(user.full_name or user.email)} | {_esc(iv.type.title())} | {_esc(iv.domain)} | {_esc(iv.difficulty)}",
            st["Normal"],
        ),
        Spacer(1, 10),
    ]
    ov = "n/a" if ev.overall is None else f"{ev.overall:.1f} / 100 ({_esc(ev.rating)})"
    S.append(Paragraph(f"Overall score: <b>{ov}</b>", st["Heading2"]))

    fb = ev.feedback or {}
    if not ev.complete:
        pc = fb.get("parameter_coverage")
        pc_txt = f"{pc*100:.0f}% of rubric parameters" if pc is not None else "partial criteria"
        S.append(Paragraph(f"Provisional: {ev.coverage*100:.0f}% category weight coverage; {pc_txt} measured.", st["Italic"]))
    if fb.get("not_measured"):
        S.append(Paragraph(f"Unmeasured / inapplicable criteria: {_esc(', '.join(fb['not_measured']))}.", st["Italic"]))
    S.append(Spacer(1, 8))

    rows = [["Category", "Weight", "Score", "Status"]]
    for k, v in ev.categories.items():
        sc = "n/a" if v["score"] is None else f"{v['score']:.1f}"
        st_lbl = "Complete" if not v.get("missing") else f"{len(v['params']) - len(v['missing'])}/{len(v['params'])} measured"
        rows.append([k.replace("_", " ").title(), f"{WEIGHTS[k]}%", sc, st_lbl])
    t = Table(rows, colWidths=[65 * mm, 25 * mm, 25 * mm, 55 * mm], hAlign="LEFT")
    t.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e293b")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ])
    )
    S += [t, Spacer(1, 12)]

    summary_txt = fb.get("overall_summary") or fb.get("narrative")
    if summary_txt:
        S += [Paragraph("Overall Interview Summary", st["Heading3"]), Paragraph(_esc(summary_txt).replace("\n", "<br/>"), st["Normal"])]

    for title, key in [
        ("Strengths", "strengths"),
        ("Areas Requiring Improvement", "weaknesses"),
        ("Improvement Suggestions", "improvement_suggestions"),
        ("Practice Recommendations", "practice_recommendations"),
        ("Action Plan", "action_plan"),
    ]:
        S.append(Paragraph(title, st["Heading3"]))
        items = fb.get(key, [])
        S += [Paragraph(f"- {_esc(x)}", st["Normal"]) for x in items] or [Paragraph("None identified.", st["Normal"])]

    resources = fb.get("learning_resources", [])
    if resources:
        S.append(Paragraph("Learning Resources", st["Heading3"]))
        for lr in resources:
            url = f" ({_esc(lr['url'])})" if lr.get("url") else ""
            S.append(Paragraph(f"- <b>{_esc(lr.get('topic'))}:</b> {_esc(lr.get('suggestion'))}{url}", st["Normal"]))

    q_evals = fb.get("question_evaluations", [])
    if q_evals:
        S.append(Paragraph("Question-wise Evaluation", st["Heading3"]))
        for qe in q_evals:
            S.append(Paragraph(f"<b>Q{qe.get('idx', 0) + 1} ({_esc(qe.get('input_mode', 'typed'))}):</b> {_esc(qe.get('question', ''))}", st["Normal"]))
            if qe.get("answer_preview"):
                S.append(Paragraph(f"Answer: {_esc(qe['answer_preview'])}", st["Normal"]))
            S.append(Paragraph(f"Evidence ({_esc(qe.get('evaluation_source', 'rule-based'))}): {_esc(qe.get('evidence', ''))}", st["Italic"]))
            if qe.get("improved_answer_example"):
                S.append(Paragraph(f"Improved Example: {_esc(qe['improved_answer_example'])}", st["Normal"]))
            S.append(Spacer(1, 6))

    pron = fb.get("pronunciation_summary") or {}
    if pron:
        S.append(Paragraph("Pronunciation & Articulation Insights", st["Heading3"]))
        if pron.get("status") == "measured":
            S.append(Paragraph(
                f"Pronunciation: <b>{pron.get('pronunciation_score')}/100</b> | Articulation: {pron.get('articulation_score')}/100 | Fluency: {pron.get('fluency_score')}/100 | Method: {_esc(pron.get('method', ''))} | ASR Confidence (separate): {pron.get('asr_confidence', 'n/a')}",
                st["Normal"],
            ))
            for pw in pron.get("problematic_words") or []:
                S.append(Paragraph(f"- <b>{_esc(pw.get('word', ''))}:</b> {_esc(pw.get('explanation', ''))} <i>Tip: {_esc(pw.get('practice_tip', ''))}</i>", st["Normal"]))
            for sg in pron.get("suggestions") or []:
                S.append(Paragraph(f"- {_esc(sg)}", st["Normal"]))
        else:
            S.append(Paragraph(_esc(pron.get("uncertainty_note", "Unmeasured (no spoken audio evidence).")), st["Italic"]))

    g_det = fb.get("grammar_details") or []
    if g_det:
        S.append(Paragraph(f"Grammar & Expression Insights ({_esc(fb.get('grammar_method', 'structural_nlp_fallback'))})", st["Heading3"]))
        for gd in g_det[:6]:
            S.append(Paragraph(
                f"- <b>{_esc(gd.get('label', ''))}:</b> \"{_esc(gd.get('highlighted_span', ''))}\" -> <b>{_esc(gd.get('corrected_sentence', ''))}</b> ({_esc(gd.get('explanation', ''))})",
                st["Normal"],
            ))

    S += [Spacer(1, 10), Paragraph(f"Limitations: {_esc(fb.get('limitations', ''))}", st["Italic"])]
    doc.build(S, onFirstPage=_draw_footer, onLaterPages=_draw_footer)
    return buf.getvalue()


def candidate_summary_pdf(user, data: dict) -> bytes:
    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=20 * mm,
        rightMargin=20 * mm,
        topMargin=18 * mm,
        bottomMargin=20 * mm,
        title="SmartHire AI - Candidate Progress Report",
    )
    st = getSampleStyleSheet()
    S = []
    if _LOGO_PATH.exists():
        S.append(RLImage(str(_LOGO_PATH), width=48 * mm, height=12.3 * mm, hAlign="LEFT"))
        S.append(Spacer(1, 6))
    S += [
        Paragraph("Candidate Progress & Analytics Summary", st["Title"]),
        Paragraph(f"Candidate: {_esc(user.full_name or user.email)} | Completed Sessions: {data.get('sessions', 0)}", st["Normal"]),
        Spacer(1, 8),
    ]
    avg = data.get("average_overall")
    best = data.get("personal_best")
    imp = data.get("improvement")
    S.append(Paragraph(f"Average Overall: <b>{'n/a' if avg is None else f'{avg:.1f}/100'}</b> | Personal Best: <b>{best['score'] if best else 'n/a'}</b> | Net Change: <b>{'n/a' if imp is None else f'{imp:+.1f}'}</b>", st["Normal"]))
    if data.get("readiness_insight"):
        S.append(Paragraph(f"Readiness Insight: {_esc(data['readiness_insight'])}", st["Italic"]))
    S.append(Spacer(1, 10))

    cat_avgs = data.get("category_averages") or {}
    if cat_avgs:
        rows = [["Category", "Average Score"]] + [[k.replace("_", " ").title(), "n/a" if v is None else f"{v:.1f}/100"] for k, v in cat_avgs.items()]
        t = Table(rows, colWidths=[95 * mm, 75 * mm], hAlign="LEFT")
        t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e293b")), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white), ("GRID", (0, 0), (-1, -1), 0.4, colors.grey)]))
        S += [Paragraph("Category Averages", st["Heading3"]), t, Spacer(1, 10)]

    obs = data.get("observed_weaknesses") or []
    if obs:
        S.append(Paragraph("Observed Weaknesses (Avg < 60)", st["Heading3"]))
        for o in obs:
            S.append(Paragraph(f"- {_esc(o['skill'].replace('_', ' ').title())}: {o['average']}/100 ({o['sessions']} sessions)", st["Normal"]))

    preds = data.get("weak_area_predictions") or []
    if preds:
        S.append(Paragraph("Statistical Trend Predictions (>= 3 Sessions)", st["Heading3"]))
        for p in preds:
            S.append(Paragraph(f"- {_esc(p['category'].replace('_', ' ').title())}: predicted {p['predicted_next']}/100 (slope {p['trend_per_session']:+.2f}/session)", st["Normal"]))

    S += [Spacer(1, 10), Paragraph(f"Methodology Note: {_esc(data.get('prediction_note', ''))}", st["Italic"])]
    doc.build(S, onFirstPage=_draw_footer, onLaterPages=_draw_footer)
    return buf.getvalue()


def recruiter_compare_pdf(ranking: list[dict], note: str) -> bytes:
    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=20 * mm,
        rightMargin=20 * mm,
        topMargin=18 * mm,
        bottomMargin=20 * mm,
        title="SmartHire AI - Recruiter Candidate Comparison",
    )
    st = getSampleStyleSheet()
    S = []
    if _LOGO_PATH.exists():
        S.append(RLImage(str(_LOGO_PATH), width=48 * mm, height=12.3 * mm, hAlign="LEFT"))
        S.append(Spacer(1, 6))
    S += [
        Paragraph("Authorized Candidate Comparison Report", st["Title"]),
        Paragraph(_esc(note), st["Italic"]),
        Spacer(1, 10),
    ]
    rows = [["Rank", "Candidate", "Type / Domain", "Difficulty", "Overall", "Coverage"]]
    for r in ranking:
        rows.append([
            str(r.get("rank", "")),
            _esc(r.get("candidate", "")),
            f"{_esc(r.get('type', ''))} / {_esc(r.get('domain', ''))}",
            _esc(r.get("difficulty", "")),
            "n/a" if r.get("overall") is None else f"{r['overall']:.1f} ({_esc(r.get('rating', ''))})",
            "Complete" if r.get("complete") else "Provisional",
        ])
    t = Table(rows, colWidths=[14 * mm, 40 * mm, 44 * mm, 22 * mm, 28 * mm, 22 * mm], hAlign="LEFT")
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e293b")), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white), ("GRID", (0, 0), (-1, -1), 0.4, colors.grey), ("FONTSIZE", (0, 0), (-1, -1), 8)]))
    S += [t, Spacer(1, 12), Paragraph("Notice: Behavioral/gaze proxies are excluded from recruiter comparisons. Scores support human review only and do not constitute automated hiring decisions.", st["Italic"])]
    doc.build(S, onFirstPage=_draw_footer, onLaterPages=_draw_footer)
    return buf.getvalue()
