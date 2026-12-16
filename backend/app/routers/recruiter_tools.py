"""Recruiter tools: overrides, human decisions, review queue, calibration, JD question bank, audit trail, rubric."""
from __future__ import annotations

import statistics
from collections import defaultdict

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..models import (
    Answer,
    AuditLog,
    Competency,
    Decision,
    InterviewSession,
    InterviewTemplate,
    Question,
    QuestionBank,
    ScoreOverride,
    User,
)
from ..pipeline import rubric
from ..pipeline.scoring import CATEGORY_PARAMETERS, PARAMETER_LABELS
from ..pipeline.worker import build_report, report_items
from ..security import get_current_user, require_roles
from ..serializers import iso
from ..services import question_bank as qb
from ..services.llm import llm
from ..services.notify import audit
from ..services.resume_parser import SKILL_TO_DOMAIN, detect_skills, pretty
from ..trust import sign_session

router = APIRouter(prefix="/api", tags=["recruiter-tools"])
staff = require_roles("recruiter", "admin")
REASON_CODES = {
    "transcription_error": "Transcription error changed the meaning",
    "evidence_misread": "The cited evidence was misread",
    "missing_context": "Context the AI could not see (e.g. follow-up discussion)",
    "rubric_misapplied": "The rubric anchor was applied incorrectly",
    "technical_issue": "Technical problem during the interview",
    "other": "Other (explain in the note)",
}
DECISIONS = {"advance", "hold", "reject"}


class OverrideIn(BaseModel):
    answer_id: int | None = None
    target: str = Field(max_length=80)
    new_value: float = Field(ge=0, le=100)
    reason_code: str
    note: str = Field("", max_length=1000)


class DecisionIn(BaseModel):
    decision: str
    note: str = Field("", max_length=2000)
    confirm: bool = False


class ReviewIn(BaseModel):
    note: str = Field("", max_length=1000)


class BankIn(BaseModel):
    title: str = Field(min_length=2, max_length=150)
    jd_text: str = Field(min_length=40, max_length=20000)


class BankEdit(BaseModel):
    title: str | None = Field(None, max_length=150)
    competencies: list[dict] | None = None
    questions: list[dict] | None = None


def _session(db: Session, sid: int) -> InterviewSession:
    s = db.get(InterviewSession, sid)
    if not s:
        raise HTTPException(404, "Interview not found")
    return s


# ----- rubric ---------------------------------------------------------------------

@router.get("/rubric")
def get_rubric(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return {"version": rubric.RUBRIC_VERSION, "levels": rubric.LEVEL_TO_SCORE,
            "competencies": [rubric.as_dict(c) for c in db.query(Competency).order_by(Competency.id).all()],
            "parameters": {cat: [{"key": k, "label": PARAMETER_LABELS[k]} for k in keys] for cat, keys in CATEGORY_PARAMETERS.items()},
            "reason_codes": REASON_CODES}


# ----- overrides --------------------------------------------------------------------

@router.post("/recruiter/interviews/{sid}/overrides")
def create_override(sid: int, body: OverrideIn, user: User = Depends(staff), db: Session = Depends(get_db)):
    if not settings.feature_overrides:
        raise HTTPException(404, "Overrides are turned off")
    s = _session(db, sid)
    if s.report_status != "ready":
        raise HTTPException(409, "Overrides can be made once the report is ready.")
    if body.reason_code not in REASON_CODES:
        raise HTTPException(400, "Pick a reason code")
    if body.reason_code == "other" and len(body.note.strip()) < 5:
        raise HTTPException(400, "Explain the reason in the note when choosing Other")
    if body.answer_id is not None:
        a = db.get(Answer, body.answer_id)
        if not a or a.session_id != s.id:
            raise HTTPException(404, "Answer not found")
        cat, _, param = body.target.partition(".")
        if param not in CATEGORY_PARAMETERS.get(cat, []):
            raise HTTPException(400, "Unknown parameter")
        item = next((i for i in report_items(db, s) if i.get("answer_id") == a.id), None)
        old = (((item or {}).get("scores") or {}).get("categories", {}).get(cat, {}).get("parameters", {}).get(param) or {}).get("score")
    else:
        cat = body.target.removeprefix("category.")
        if cat not in CATEGORY_PARAMETERS or not body.target.startswith("category."):
            raise HTTPException(400, "Target must be category.<name> for a session-level override")
        old = getattr(s, f"{cat}_score")
    version = db.query(ScoreOverride).filter(ScoreOverride.session_id == s.id, ScoreOverride.answer_id == body.answer_id,
                                              ScoreOverride.target == body.target).count() + 1
    o = ScoreOverride(session_id=s.id, answer_id=body.answer_id, target=body.target, old_value=old, new_value=body.new_value,
                      reason_code=body.reason_code, note=body.note.strip(), user_id=user.id, version=version)
    db.add(o)
    db.commit()
    agg = build_report(db, s, with_feedback=False)
    sign_session(db, s)  # a legitimate change starts a new "unchanged since"
    audit(db, user.id, "score_override", f"{body.target} {old} -> {body.new_value} ({body.reason_code}) v{version}",
          "session", s.id, s.user_id)
    return {"id": o.id, "version": version, "old_value": old, "new_value": body.new_value,
            "overall": agg["overall"], "rating": agg["rating"]}


# ----- decisions (a human decides) --------------------------------------------------

@router.post("/recruiter/interviews/{sid}/decision")
def make_decision(sid: int, body: DecisionIn, user: User = Depends(staff), db: Session = Depends(get_db)):
    s = _session(db, sid)
    if body.decision not in DECISIONS:
        raise HTTPException(400, "Decision must be advance, hold or reject")
    if body.decision == "reject" and not (body.confirm and len(body.note.strip()) >= 10):
        raise HTTPException(400, "Rejecting needs a confirmation and a note of at least 10 characters explaining the human reason.")
    d = Decision(session_id=s.id, decision=body.decision, note=body.note.strip(), user_id=user.id)
    db.add(d)
    db.commit()
    audit(db, user.id, "decision", f"{body.decision}: {body.note[:200]}", "session", s.id, s.user_id)
    return {"id": d.id, "decision": d.decision, "at": iso(d.created_at)}


# ----- human review queue (low-confidence scores) -----------------------------------

@router.get("/recruiter/review")
def review_queue(user: User = Depends(staff), db: Session = Depends(get_db)):
    rows = (db.query(Answer, Question, InterviewSession, User)
            .join(Question, Question.id == Answer.question_id)
            .join(InterviewSession, InterviewSession.id == Answer.session_id)
            .join(User, User.id == InterviewSession.user_id)
            .filter(Answer.needs_review.is_(True)).order_by(Answer.updated_at.desc()).limit(200).all())
    out = []
    for a, q, s, u in rows:
        disagreements = [{"competency": k, "run_levels": v.get("run_levels"), "kind": v.get("status"),
                          "claimed_level": v.get("claimed_level")} for k, v in ((a.judged or {}).get("competencies") or {}).items()
                         if v.get("status") in ("low_confidence", "unverified")]
        out.append({"answer_id": a.id, "session_id": s.id, "candidate": u.name, "candidate_id": u.id, "question": q.text,
                    "title": s.title, "disagreements": disagreements, "updated_at": iso(a.updated_at)})
    return out


@router.post("/recruiter/answers/{aid}/reviewed")
def mark_reviewed(aid: int, body: ReviewIn, user: User = Depends(staff), db: Session = Depends(get_db)):
    a = db.get(Answer, aid)
    if not a:
        raise HTTPException(404, "Answer not found")
    a.needs_review = False
    db.commit()
    s = db.get(InterviewSession, a.session_id)
    audit(db, user.id, "review_complete", f"answer {aid}: {body.note[:200]}", "answer", aid, s.user_id if s else None)
    return {"ok": True}


# ----- calibration ----------------------------------------------------------------

@router.get("/recruiter/calibration")
def calibration(template_id: int | None = None, user: User = Depends(staff), db: Session = Depends(get_db)):
    if not settings.feature_calibration:
        raise HTTPException(404, "Calibration is turned off")
    templates = (db.query(InterviewTemplate.id, InterviewTemplate.name)
                 .join(InterviewSession, InterviewSession.template_id == InterviewTemplate.id)
                 .filter(InterviewSession.report_status == "ready").distinct().all())
    q = db.query(InterviewSession).filter(InterviewSession.report_status == "ready")
    if template_id:
        q = q.filter(InterviewSession.template_id == template_id)
    sessions = q.order_by(InterviewSession.overall_score.desc().nullslast()).limit(60).all()
    comps = {c.key: c.name for c in db.query(Competency).all()}
    candidates, per_question = [], defaultdict(list)
    for s in sessions:
        owner = db.get(User, s.user_id)
        if owner is None:
            continue
        comp_scores: dict[str, list[float]] = defaultdict(list)
        for it in report_items(db, s):
            if it.get("skipped"):
                continue
            cats = (it.get("scores") or {}).get("categories") or {}
            tech = cats.get("technical", {}).get("score")
            if tech is not None and not it["is_followup"]:
                per_question[it["question"]].append({"candidate": owner.name, "session_id": s.id, "score": tech})
            for cat in cats.values():
                for k, p in (cat.get("parameters") or {}).items():
                    if k in comps and p.get("score") is not None:
                        comp_scores[k].append(p["score"])
        candidates.append({"session_id": s.id, "candidate": owner.name, "candidate_id": owner.id, "overall": s.overall_score,
                           "rating": s.rating, "categories": {c: getattr(s, f"{c}_score") for c in CATEGORY_PARAMETERS},
                           "competencies": {k: round(sum(v) / len(v), 1) for k, v in comp_scores.items()}})
    questions = []
    for text, rows in per_question.items():
        vals = [r["score"] for r in rows]
        sd = statistics.pstdev(vals) if len(vals) > 1 else None
        rng = (max(vals) - min(vals)) if vals else None
        flag = None
        if len(vals) >= 3 and sd is not None and (sd < 8 or (rng or 0) < 15):
            flag = f"Scores cluster within {rng:.0f} points (spread {sd:.1f}); this question is not separating candidates."
        questions.append({"question": text, "n": len(vals), "mean": round(sum(vals) / len(vals), 1) if vals else None,
                          "spread": round(sd, 1) if sd is not None else None, "min": min(vals) if vals else None,
                          "max": max(vals) if vals else None, "scores": rows, "flag": flag})
    questions.sort(key=lambda x: (-x["n"], x["question"]))
    return {"templates": [{"id": t, "name": n} for t, n in templates], "template_id": template_id,
            "competencies": comps, "candidates": candidates, "questions": questions}


# ----- JD to question bank ----------------------------------------------------------

SOFT_TO_COMPETENCY = {"leadership": "problem_solving", "stakeholder management": "professional_communication",
                      "communication": "professional_communication", "presentation": "response_organization",
                      "problem solving": "problem_solving", "team management": "problem_solving",
                      "negotiation": "professional_communication", "mentoring": "problem_solving",
                      "decision making": "problem_solving"}


def _rules_bank(jd: str) -> dict:
    skills = detect_skills(jd)
    comps, questions, used = [], [], set()
    for cat, terms in skills.items():
        for t in terms[:6]:
            maps = SOFT_TO_COMPETENCY.get(t) or ("domain_knowledge" if cat not in ("Soft Skills",) else "problem_solving")
            comps.append({"name": pretty(t), "from_jd": t, "maps_to": maps, "category": cat})
    domains = []
    for terms in skills.values():
        for t in terms:
            d = SKILL_TO_DOMAIN.get(t)
            if d and d not in domains and d in qb.TECHNICAL:
                domains.append(d)
    for d in domains[:3]:
        for diff, text, kw, ideal in qb.TECHNICAL[d][1:3]:
            if text not in used:
                used.add(text)
                questions.append({"text": text, "category": "technical", "competency": "technical_accuracy",
                                  "difficulty": diff, "expected_keywords": kw, "ideal_answer": ideal})
    soft = [c for c in comps if c["category"] in ("Soft Skills", "Business & Management")][:3]
    pool = list(qb.BEHAVIORAL)
    for c in soft or [{"name": "Ownership", "maps_to": "problem_solving"}]:
        diff, text, kw, ideal = pool.pop(0)
        questions.append({"text": text, "category": "behavioral", "competency": c["maps_to"], "difficulty": diff,
                          "expected_keywords": kw, "ideal_answer": ideal, "probes": c["name"]})
    return {"competencies": comps[:12], "questions": questions[:8], "generated_by": "rules"}


@router.post("/recruiter/question-banks")
def create_bank(body: BankIn, user: User = Depends(staff), db: Session = Depends(get_db)):
    if not settings.feature_jd_bank:
        raise HTTPException(404, "The question bank is turned off")
    out = _rules_bank(body.jd_text)
    keys = [c.key for c in db.query(Competency).all()]
    data, meta = llm.complete_json_meta(
        "You are a hiring manager turning a job description into a structured interview. "
        "Never ask about age, family, health, religion, nationality or other protected traits.",
        f"Job description:\n{body.jd_text[:8000]}\n\nRubric competencies you may map to: {keys}.\n"
        'Return JSON {"competencies": [{"name": str, "from_jd": "phrase from the JD", "maps_to": one of the rubric keys}], '
        '"questions": [{"text": str, "category": "technical|behavioral|hr", "competency": rubric key, '
        '"expected_keywords": [4 to 6 short keywords], "ideal_answer": "2 sentences"}]} with 6 to 8 questions.', 2000, 0.3)
    if data and data.get("questions"):
        qs = [q for q in data["questions"] if isinstance(q, dict) and q.get("text")][:10]
        cs = [c for c in data.get("competencies") or [] if isinstance(c, dict) and c.get("name")][:12]
        if qs:
            out = {"competencies": [dict(c, maps_to=c.get("maps_to") if c.get("maps_to") in keys else "domain_knowledge") for c in cs],
                   "questions": [dict(q, category=q.get("category") if q.get("category") in ("technical", "behavioral", "hr") else "technical",
                                      competency=q.get("competency") if q.get("competency") in keys else "answer_completeness") for q in qs],
                   "generated_by": meta.provider}
    bank = QuestionBank(created_by=user.id, title=body.title, jd_text=body.jd_text, competencies=out["competencies"],
                        questions=out["questions"], generated_by=out["generated_by"])
    db.add(bank)
    db.commit()
    audit(db, user.id, "question_bank_create", bank.title, "question_bank", bank.id)
    return _bank_out(bank)


def _bank_out(b: QuestionBank) -> dict:
    return {"id": b.id, "title": b.title, "jd_text": b.jd_text, "competencies": b.competencies, "questions": b.questions,
            "status": b.status, "generated_by": b.generated_by, "template_id": b.template_id, "created_at": iso(b.created_at)}


def _own_bank(db: Session, bid: int, user: User) -> QuestionBank:
    b = db.get(QuestionBank, bid)
    if not b or (b.created_by != user.id and user.role != "admin"):
        raise HTTPException(404, "Question bank not found")
    return b


@router.get("/recruiter/question-banks")
def list_banks(user: User = Depends(staff), db: Session = Depends(get_db)):
    q = db.query(QuestionBank)
    if user.role != "admin":
        q = q.filter(QuestionBank.created_by == user.id)
    return [_bank_out(b) for b in q.order_by(QuestionBank.id.desc()).all()]


@router.get("/recruiter/question-banks/{bid}")
def get_bank(bid: int, user: User = Depends(staff), db: Session = Depends(get_db)):
    return _bank_out(_own_bank(db, bid, user))


@router.put("/recruiter/question-banks/{bid}")
def edit_bank(bid: int, body: BankEdit, user: User = Depends(staff), db: Session = Depends(get_db)):
    b = _own_bank(db, bid, user)
    if b.status == "approved":
        raise HTTPException(409, "This bank is approved. Create a new one to make changes.")
    if body.title:
        b.title = body.title
    if body.competencies is not None:
        b.competencies = body.competencies[:20]
    if body.questions is not None:
        clean = []
        for q in body.questions[:15]:
            if str(q.get("text", "")).strip():
                clean.append({"text": str(q["text"]).strip()[:600], "category": q.get("category") if q.get("category") in ("technical", "behavioral", "hr", "aptitude") else "technical",
                              "competency": q.get("competency"), "expected_keywords": [str(k)[:60] for k in (q.get("expected_keywords") or [])][:8],
                              "ideal_answer": str(q.get("ideal_answer") or "")[:1000]})
        b.questions = clean
    db.commit()
    return _bank_out(b)


@router.post("/recruiter/question-banks/{bid}/approve")
def approve_bank(bid: int, user: User = Depends(staff), db: Session = Depends(get_db)):
    b = _own_bank(db, bid, user)
    if not b.questions:
        raise HTTPException(400, "Add at least one question before approving")
    if b.status == "approved":
        return _bank_out(b)
    cats = {q["category"] for q in b.questions}
    t = InterviewTemplate(created_by=user.id, name=b.title, description=f"Approved from job description bank #{b.id}",
                          interview_type=cats.pop() if len(cats) == 1 else "mixed", domain="general", difficulty="medium",
                          num_questions=len(b.questions), time_per_question=150, custom_questions=b.questions)
    db.add(t)
    db.flush()
    b.status, b.template_id = "approved", t.id
    db.commit()
    audit(db, user.id, "question_bank_approve", f"bank {b.id} -> template {t.id}", "question_bank", b.id)
    return _bank_out(b)


# ----- audit trail ----------------------------------------------------------------

@router.get("/recruiter/candidates/{cid}/audit")
def candidate_audit(cid: int, user: User = Depends(staff), db: Session = Depends(get_db)):
    rows = (db.query(AuditLog, User).outerjoin(User, User.id == AuditLog.user_id)
            .filter(AuditLog.candidate_id == cid).order_by(AuditLog.id.desc()).limit(300).all())
    return [{"at": iso(a.created_at), "who": u.name if u else "system or share link", "role": u.role if u else None,
             "action": a.action, "detail": a.detail, "target_type": a.target_type, "target_id": a.target_id}
            for a, u in rows]
