"""PDF report. Built from the same payload as the on-screen report, with the same sections in the same order."""
from __future__ import annotations

from io import BytesIO

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from ..config import settings
from ..pipeline.scoring import CATEGORY_LABELS, PARAMETER_LABELS

INK = colors.HexColor("#0e0e0e")
ACCENT = colors.HexColor("#0e0e0e")
MUTED = colors.HexColor("#525252")
LINE = colors.HexColor("#d9d9d6")


def _esc(s) -> str:
    return str(s if s is not None else "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _ts(t) -> str:
    if t is None:
        return ""
    t = float(t)
    return f"{int(t // 60)}:{int(t % 60):02d}"


def _fmt(v) -> str:
    return "Insufficient evidence" if v is None else f"{v:.0f}"


def _cite(e: dict) -> str:
    q = f"Q{e['question_order']} " if e.get("question_order") else ""
    return f"{q}{_ts(e.get('start'))}-{_ts(e.get('end'))} “{_esc(e.get('quote', ''))[:160]}”"


def build_pdf(report: dict) -> bytes:
    buf = BytesIO()
    s = report["session"]
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm,
                            bottomMargin=16 * mm, title=f"SmartHire report {s['id']}",
                            subject=(report.get("verification") or {}).get("code") or "")
    ss = getSampleStyleSheet()
    h1 = ParagraphStyle("h1", parent=ss["Title"], textColor=INK, fontSize=19, alignment=0, spaceAfter=2)
    h2 = ParagraphStyle("h2", parent=ss["Heading2"], textColor=ACCENT, fontSize=12.5, spaceBefore=10, spaceAfter=4)
    h3 = ParagraphStyle("h3", parent=ss["Heading3"], textColor=INK, fontSize=10.5, spaceBefore=6, spaceAfter=2)
    body = ParagraphStyle("b", parent=ss["BodyText"], textColor=INK, fontSize=9.5, leading=13)
    small = ParagraphStyle("s", parent=body, textColor=MUTED, fontSize=8.3, leading=11)
    story: list = []

    # 1. Header
    story += [Paragraph(_esc(f"Interview report: {report['candidate']['name']}"), h1),
              Paragraph(_esc(f"{s['title']}. {s['interview_type'].title()}, {s['difficulty']}, {s.get('mode', 'practice')} mode. "
                             f"Completed {(s.get('completed_at') or '')[:10]}."), small), Spacer(1, 6)]
    v = report.get("verification")
    if v and v.get("code"):
        line = (f"Verified: unchanged since {(v.get('signed_at') or '')[:16].replace('T', ' ')} UTC. " if v.get("status") == "pass"
                else "Verification failed: this report changed after it was signed. ")
        story += [Paragraph(_esc(f"{line}Verification code {v['code']}. Check it at {settings.app_url.rstrip('/')}/verify."), small), Spacer(1, 4)]
    # 2. Overall
    sc = report["scores"]
    if sc.get("overall") is None:
        story.append(Paragraph("<b>Overall: insufficient evidence.</b> Fewer than three categories had enough evidence to score.", body))
    else:
        label = " (partial)" if report.get("partial") else ""
        story.append(Paragraph(f"<b>Overall {sc['overall']:.0f}/100, {_esc(sc.get('rating'))}{label}</b>", body))
    fb = report.get("feedback") or {}
    if fb.get("headline"):
        story.append(Paragraph(_esc(fb["headline"]), body))
    # 3. Categories
    rows = [["Category", "Weight", "Score"]]
    used = report.get("weights_used") or {}
    for c in ("communication", "confidence", "technical", "professionalism"):
        w = used.get(c, report["weights"].get(c, 0))
        rows.append([CATEGORY_LABELS[c], f"{w * 100:.0f}%", _fmt(sc.get(c))])
    t = Table(rows, colWidths=[85 * mm, 30 * mm, 55 * mm])
    t.setStyle(TableStyle([("FONT", (0, 0), (-1, 0), "Helvetica-Bold", 9.5), ("FONT", (0, 1), (-1, -1), "Helvetica", 9.5),
                           ("TEXTCOLOR", (0, 0), (-1, -1), INK), ("LINEBELOW", (0, 0), (-1, 0), 0.6, ACCENT),
                           ("LINEBELOW", (0, 1), (-1, -1), 0.3, LINE), ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]))
    story += [Spacer(1, 6), t]
    for cat, o in (report.get("category_overrides") or {}).items():
        story.append(Paragraph(_esc(f"{CATEGORY_LABELS.get(cat, cat)} was changed by a recruiter from {_fmt(o.get('ai'))} to {_fmt(o.get('human'))}."), small))
    # 4. Recruiter section
    if report.get("recommendation"):
        r = report["recommendation"]
        story += [Paragraph("Suggested next step (a recruiter decides)", h2), Paragraph(_esc(f"{r['label']}. {r['detail']}"), body)]
    for d in report.get("decisions") or []:
        story.append(Paragraph(_esc(f"Decision by {d['by']}: {d['decision']} on {(d['at'] or '')[:10]}. {d['note']}"), small))
    for o in report.get("overrides") or []:
        story.append(Paragraph(_esc(f"Override v{o['version']} by {o['by']}: {o['target']} {_fmt(o['old_value'])} to {o['new_value']:.0f} ({o['reason_code']}). {o['note']}"), small))
    # 5. Feedback
    for key, label in (("strengths", "What went well"), ("weaknesses", "What held you back"), ("suggestions", "How to improve")):
        items = fb.get(key) or []
        if items:
            story.append(Paragraph(label, h2))
            for it in items:
                story.append(Paragraph(f"&bull; {_esc(it['text'])}", body))
                for e in it.get("evidence") or []:
                    story.append(Paragraph(f"&nbsp;&nbsp;&nbsp;{_cite(e)}", small))
    if fb.get("practice_recommendations"):
        story.append(Paragraph("Practice plan", h2))
        story += [Paragraph(f"&bull; {_esc(p)}", body) for p in fb["practice_recommendations"]]
    if fb.get("learning_resources"):
        story.append(Paragraph("Learning resources", h2))
        story += [Paragraph(f"&bull; {_esc(r['name'])} <font color='#5d6a66'>{_esc(r.get('url'))}</font>", body) for r in fb["learning_resources"]]
    # 6. Question by question
    story.append(Paragraph("Question by question", h2))
    for i, q in enumerate(report.get("questions", []), 1):
        a = q.get("answer") or {}
        block = [Paragraph(f"<b>{i}. {_esc(q['text'])}</b>" + (" (follow-up)" if q.get("is_followup") else ""), h3)]
        if q.get("skipped") or not a:
            block.append(Paragraph("Skipped.", small))
            story.append(KeepTogether(block))
            continue
        m = a.get("measured") or {}
        lo, hi = m.get("wpm_target") or (130, 160)
        bits = [f"{m.get('word_count', 0)} words", f"{m.get('duration_sec', 0)} s"]
        if m.get("wpm"):
            bits.append(f"{m['wpm']:.0f} wpm (target {lo} to {hi})")
        if m.get("filler_rate") is not None:
            bits.append(f"{m.get('filler_count', 0)} fillers ({m['filler_rate']:.1f} per 100 words)")
        bits.append(f"{len(m.get('long_pauses') or [])} pauses over 2 s")
        block.append(Paragraph("Measured: " + _esc(", ".join(bits)) + ("" if m.get("word_level") else ". Timings estimated."), small))
        cats = (a.get("scores") or {}).get("categories", {})
        line = " | ".join(f"{CATEGORY_LABELS[c]} {_fmt(cats.get(c, {}).get('score'))}" for c in CATEGORY_LABELS)
        block.append(Paragraph(_esc(line), small))
        for c in cats.values():
            for k, p in c.get("parameters", {}).items():
                if p.get("basis") == "judged" and p.get("status") != "not_applicable":
                    lvl = p.get("level")
                    head = f"{PARAMETER_LABELS[k]}: " + ("insufficient evidence" if p.get("score") is None else f"level {lvl:g} of 5")
                    if p.get("status") == "low_confidence":
                        head += " (low confidence, sent for human review)"
                    if p.get("status") == "overridden":
                        head += f" (changed by a recruiter to {p['score']:.0f})"
                    block.append(Paragraph(_esc(head) + (f". <i>{_esc(p['anchor'])}</i>" if p.get("anchor") else ""), body))
                    for e in (p.get("evidence") or [])[:2]:
                        block.append(Paragraph(f"&nbsp;&nbsp;&nbsp;{_ts(e.get('start'))}-{_ts(e.get('end'))} “{_esc(e.get('quote'))[:160]}”", small))
        star = (a.get("judged") or {}).get("star")
        if star and star.get("gaps"):
            for g in star["gaps"]:
                block.append(Paragraph(f"&bull; {_esc(g['message'])}", small))
        for tip in (a.get("feedback") or {}).get("tips", [])[:3]:
            block.append(Paragraph(f"&rarr; {_esc(tip['text'])}", small))
        story.append(KeepTogether(block[:4]))
        story += block[4:]
        story.append(Spacer(1, 4))
    # 7. Method
    story += [Spacer(1, 8), Paragraph(
        "Method: measured metrics are computed from word timings and audio; judged competencies are scored against "
        "anchored rubric levels with quoted evidence, or reported as insufficient evidence. Accent, appearance, facial "
        "expression and personal traits are never scored. Scores support, and never replace, a human decision.", small)]
    doc.build(story)
    return buf.getvalue()
