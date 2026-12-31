import csv
import json
import os
from collections import Counter
from datetime import datetime, timedelta, timezone
from io import StringIO
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session
from .. import questions, reports
from ..cache import cache_delete_prefix, cache_get, cache_set, redis_ping
from ..config import settings
from ..deps import audit, current_user, get_db, require_roles
from ..models import (
    aware,
    AuditLog,
    CandidateGoal,
    DeviceToken,
    Evaluation,
    Interview,
    InterviewTemplate,
    Notification,
    NotificationPreference,
    PlatformSetting,
    Resume,
    User,
)
from ..notify import notify
from ..rubric import PARAMS, WEIGHTS

router = APIRouter(prefix="/api", tags=["analytics"])
ALL_RUBRIC_PARAMS = [p for plist in PARAMS.values() for p in plist]


def _slope(ys: list[float]) -> float:
    n = len(ys)
    if n < 2:
        return 0.0
    xs = range(n)
    mx, my = (n - 1) / 2, sum(ys) / n
    d = sum((x - mx) ** 2 for x in xs)
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / d


def _group_stats(ivs: list[Interview], key_fn) -> list[dict]:
    buckets: dict[str, list[float]] = {}
    for iv in ivs:
        k = key_fn(iv)
        buckets.setdefault(k, []).append(float(iv.evaluation.overall))
    out = []
    for k, vals in sorted(buckets.items()):
        out.append({
            "label": k,
            "count": len(vals),
            "average_overall": round(sum(vals) / len(vals), 1),
            "best_overall": round(max(vals), 1),
        })
    return out


def candidate_analytics(
    db: Session,
    user_id: int,
    only_shared: bool = False,
    start_date: str | None = None,
    end_date: str | None = None,
    interview_type: str | None = None,
    domain: str | None = None,
    difficulty: str | None = None,
) -> dict:
    is_unfiltered = not any([start_date, end_date, interview_type, domain, difficulty])
    cache_key = f"analytics:cand:{user_id}:shared={int(only_shared)}"
    if is_unfiltered:
        cached = cache_get(cache_key)
        if cached:
            return cached

    q = select(Interview).where(Interview.user_id == user_id, Interview.status == "completed").order_by(Interview.completed_at)
    if only_shared:
        q = q.where(Interview.shared_with_recruiters.is_(True))
    if interview_type:
        q = q.where(Interview.type == interview_type)
    if domain:
        q = q.where(func.lower(Interview.domain).contains(domain.strip().lower()))
    if difficulty:
        q = q.where(Interview.difficulty == difficulty)

    ivs = [i for i in db.scalars(q) if i.evaluation and i.evaluation.overall is not None]
    if start_date:
        try:
            sd = datetime.fromisoformat(start_date.replace("Z", "+00:00"))
            if sd.tzinfo is None:
                sd = sd.replace(tzinfo=timezone.utc)
            ivs = [i for i in ivs if i.completed_at and aware(i.completed_at) >= sd]
        except ValueError:
            pass
    if end_date:
        try:
            ed = datetime.fromisoformat(end_date.replace("Z", "+00:00"))
            if ed.tzinfo is None:
                ed = ed.replace(tzinfo=timezone.utc) + timedelta(days=1)
            ivs = [i for i in ivs if i.completed_at and aware(i.completed_at) <= ed]
        except ValueError:
            pass

    def _as_dict(val):
        if isinstance(val, dict):
            return val
        if isinstance(val, str):
            try:
                parsed = json.loads(val)
                return parsed if isinstance(parsed, dict) else {}
            except Exception:
                return {}
        return {}

    trend = [
        {
            "interview_id": i.id,
            "date": i.completed_at.isoformat() if i.completed_at else None,
            "type": i.type,
            "domain": i.domain,
            "difficulty": i.difficulty,
            "overall": i.evaluation.overall,
            "rating": i.evaluation.rating,
            "complete": i.evaluation.complete,
            "rubric_version": getattr(i.evaluation, "rubric_version", "1.0"),
            **{c: v.get("score") for c, v in _as_dict(i.evaluation.categories).items() if isinstance(v, dict)},
        }
        for i in ivs
    ]

    skills: dict[str, list[float]] = {}
    strength_counter: Counter[str] = Counter()
    weakness_counter: Counter[str] = Counter()
    for i in ivs:
        for c in _as_dict(i.evaluation.categories).values():
            if not isinstance(c, dict):
                continue
            for p, v in (c.get("params") or {}).items():
                if v is not None:
                    skills.setdefault(p, []).append(float(v))
        fb = _as_dict(i.evaluation.feedback)
        for s in fb.get("strengths") or []:
            strength_counter[s.split(" (")[0]] += 1
        for w in fb.get("weaknesses") or []:
            weakness_counter[w.split(" (")[0]] += 1

    skill_avg = {p: round(sum(v) / len(v), 1) for p, v in skills.items()}
    skill_counts = {p: len(v) for p, v in skills.items()}

    cat_avgs = {}
    for cat in WEIGHTS:
        vals = [t[cat] for t in trend if t.get(cat) is not None]
        cat_avgs[cat] = round(sum(vals) / len(vals), 1) if vals else None

    observed_weaknesses = [
        {"skill": p, "average": avg, "sessions": skill_counts[p]}
        for p, avg in sorted(skill_avg.items(), key=lambda x: x[1])
        if avg < 60.0
    ]
    insufficiently_assessed = [p for p in ALL_RUBRIC_PARAMS if skill_counts.get(p, 0) < 2]

    weak_preds = []
    improving_areas = []
    for cat in WEIGHTS:
        ys = [t[cat] for t in trend if t.get(cat) is not None]
        if len(ys) >= 3:
            s = _slope(ys)
            pred = max(0.0, min(100.0, ys[-1] + s))
            if pred < 60 or s < -3:
                weak_preds.append({
                    "category": cat,
                    "predicted_next": round(pred, 1),
                    "trend_per_session": round(s, 2),
                    "basis_sessions": len(ys),
                    "confidence": "moderate" if len(ys) >= 5 else "low",
                })
            elif s >= 2.0:
                improving_areas.append({
                    "category": cat,
                    "trend_per_session": round(s, 2),
                    "latest": round(ys[-1], 1),
                    "basis_sessions": len(ys),
                })

    personal_best = None
    if trend:
        best = max(trend, key=lambda t: t["overall"])
        personal_best = {
            "score": best["overall"],
            "interview_id": best["interview_id"],
            "date": best["date"],
            "type": best["type"],
            "domain": best["domain"],
        }

    now = datetime.now(timezone.utc)
    sessions_7d = sum(1 for i in ivs if i.completed_at and (now - aware(i.completed_at)).days < 7)
    sessions_30d = sum(1 for i in ivs if i.completed_at and (now - aware(i.completed_at)).days < 30)
    active_days_30d = len({aware(i.completed_at).date() for i in ivs if i.completed_at and (now - aware(i.completed_at)).days < 30})

    weekly_buckets: dict[str, list[float]] = {}
    monthly_buckets: dict[str, list[float]] = {}
    for i in ivs:
        if not i.completed_at:
            continue
        dt = aware(i.completed_at)
        wk = f"{dt.isocalendar()[0]}-W{dt.isocalendar()[1]:02d}"
        mo = dt.strftime("%Y-%m")
        weekly_buckets.setdefault(wk, []).append(float(i.evaluation.overall))
        monthly_buckets.setdefault(mo, []).append(float(i.evaluation.overall))

    weekly_summary = [{"period": k, "sessions": len(v), "average_overall": round(sum(v) / len(v), 1)} for k, v in sorted(weekly_buckets.items())[-8:]]
    monthly_summary = [{"period": k, "sessions": len(v), "average_overall": round(sum(v) / len(v), 1)} for k, v in sorted(monthly_buckets.items())[-6:]]

    # Resume-based skill gap recommendations
    latest_resume = db.scalar(select(Resume).where(Resume.user_id == user_id).order_by(Resume.id.desc()).limit(1))
    resume_skills = []
    focus_areas = []
    if latest_resume and isinstance(latest_resume.parsed, dict):
        resume_skills = (latest_resume.parsed.get("skills") or [])[:12]
        focus_areas = (latest_resume.parsed.get("interview_focus_areas") or [])[:5]
    assessed_domains = {i.domain.lower() for i in ivs}
    resume_skill_gaps = [s for s in resume_skills if not any(s.lower() in d for d in assessed_domains)][:6]

    recommended_practice = []
    if observed_weaknesses:
        top_w = observed_weaknesses[0]
        recommended_practice.append({
            "title": f"Target {top_w['skill'].replace('_', ' ').title()}",
            "reason": f"Observed average {top_w['average']}/100 across {top_w['sessions']} session(s).",
            "type": "technical" if "technical" in top_w["skill"] or "domain" in top_w["skill"] else "behavioral",
            "domain": resume_skill_gaps[0] if resume_skill_gaps else (ivs[-1].domain if ivs else "Software Engineering"),
            "difficulty": "medium",
        })
    if focus_areas:
        recommended_practice.append({
            "title": f"Resume Focus: {focus_areas[0]}",
            "reason": "Derived from your uploaded resume's interview focus areas.",
            "type": "technical",
            "domain": focus_areas[0][:50],
            "difficulty": "medium",
        })

    avg_overall = round(sum(t["overall"] for t in trend) / len(trend), 1) if trend else None
    if len(ivs) == 0:
        readiness_insight = "No completed interviews in this selection yet. Complete a mock interview to unlock baseline analytics."
    elif len(ivs) < 3:
        readiness_insight = f"Baseline established from {len(ivs)} session(s) (avg {avg_overall}/100). Complete at least 3 sessions for reliable trend predictions."
    else:
        imp = round(trend[-1]["overall"] - trend[0]["overall"], 1)
        dir_txt = "improving" if imp > 2 else ("declining" if imp < -2 else "steady")
        readiness_insight = f"Across {len(ivs)} sessions, your performance is {dir_txt} (avg {avg_overall}/100, net change {imp:+.1f} pts)."

    result = {
        "sessions": len(ivs),
        "trend": trend,
        "category_averages": cat_avgs,
        "skill_averages": skill_avg,
        "skill_counts": skill_counts,
        "personal_best": personal_best,
        "by_type": _group_stats(ivs, lambda i: i.type),
        "by_domain": _group_stats(ivs, lambda i: i.domain),
        "by_difficulty": _group_stats(ivs, lambda i: i.difficulty),
        "consistency": {
            "sessions_last_7d": sessions_7d,
            "sessions_last_30d": sessions_30d,
            "active_days_30d": active_days_30d,
        },
        "weekly_summary": weekly_summary,
        "monthly_summary": monthly_summary,
        "strengths_recurring": [{"item": k, "count": v} for k, v in strength_counter.most_common(5)],
        "weaknesses_recurring": [{"item": k, "count": v} for k, v in weakness_counter.most_common(5)],
        "observed_weaknesses": observed_weaknesses,
        "improving_areas": improving_areas,
        "insufficiently_assessed_skills": insufficiently_assessed,
        "weak_area_predictions": weak_preds,
        "resume_skill_gaps": resume_skill_gaps,
        "recommended_practice": recommended_practice,
        "readiness_insight": readiness_insight,
        "prediction_note": "Predictions require at least 3 completed sessions per category and are simple linear trends with uncertainty, not guarantees.",
        "average_overall": avg_overall,
        "improvement": round(trend[-1]["overall"] - trend[0]["overall"], 1) if len(trend) > 1 else None,
    }
    if is_unfiltered:
        cache_set(cache_key, result, ttl_seconds=120)
    return result


@router.get("/analytics/me")
def my_analytics(
    start_date: str | None = None,
    end_date: str | None = None,
    interview_type: str | None = None,
    domain: str | None = None,
    difficulty: str | None = None,
    u: User = Depends(require_roles("candidate")),
    db: Session = Depends(get_db),
):
    return candidate_analytics(db, u.id, False, start_date, end_date, interview_type, domain, difficulty)


@router.get("/analytics/me/summary.pdf")
def my_summary_pdf(u: User = Depends(require_roles("candidate")), db: Session = Depends(get_db)):
    data = candidate_analytics(db, u.id)
    return Response(
        reports.candidate_summary_pdf(u, data),
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="smarthire-progress-summary.pdf"'},
    )


@router.get("/analytics/me/export.csv")
def my_analytics_csv(u: User = Depends(require_roles("candidate")), db: Session = Depends(get_db)):
    data = candidate_analytics(db, u.id)
    buf = StringIO()
    w = csv.writer(buf)
    w.writerow(["interview_id", "date", "type", "domain", "difficulty", "overall", "rating", "complete", "communication", "confidence", "technical_relevance", "professionalism"])
    for t in data["trend"]:
        w.writerow([
            t["interview_id"], t["date"], t["type"], t["domain"], t["difficulty"],
            t["overall"], t["rating"], t["complete"],
            t.get("communication"), t.get("confidence"), t.get("technical_relevance"), t.get("professionalism"),
        ])
    return Response(
        buf.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="smarthire-analytics.csv"'},
    )


# ---- Candidate Goals ----
class GoalIn(BaseModel):
    title: str = Field(min_length=2, max_length=160)
    target_category: Literal["overall", "communication", "confidence", "technical_relevance", "professionalism"] = "overall"
    target_score: float = Field(default=75.0, ge=10, le=100)
    target_date: datetime | None = None


class GoalPatch(BaseModel):
    completed: bool | None = None
    title: str | None = Field(default=None, min_length=2, max_length=160)
    target_score: float | None = Field(default=None, ge=10, le=100)


@router.get("/goals")
def list_goals(u: User = Depends(require_roles("candidate")), db: Session = Depends(get_db)):
    rows = db.scalars(select(CandidateGoal).where(CandidateGoal.user_id == u.id).order_by(CandidateGoal.id.desc())).all()
    return [
        {
            "id": g.id,
            "title": g.title,
            "target_category": g.target_category,
            "target_score": g.target_score,
            "target_date": g.target_date,
            "completed": g.completed,
            "completed_at": g.completed_at,
            "created_at": g.created_at,
        }
        for g in rows
    ]


@router.post("/goals", status_code=201)
def create_goal(b: GoalIn, u: User = Depends(require_roles("candidate")), db: Session = Depends(get_db)):
    g = CandidateGoal(user_id=u.id, **b.model_dump())
    db.add(g)
    db.commit()
    db.refresh(g)
    return {"id": g.id, "title": g.title, "target_category": g.target_category, "target_score": g.target_score, "target_date": g.target_date, "completed": g.completed}


@router.patch("/goals/{gid}")
def patch_goal(gid: int, b: GoalPatch, u: User = Depends(require_roles("candidate")), db: Session = Depends(get_db)):
    g = db.get(CandidateGoal, gid)
    if not g or g.user_id != u.id:
        raise HTTPException(404, "Goal not found")
    if b.title is not None:
        g.title = b.title
    if b.target_score is not None:
        g.target_score = b.target_score
    if b.completed is not None:
        g.completed = b.completed
        g.completed_at = datetime.now(timezone.utc) if b.completed else None
    db.commit()
    return {"id": g.id, "title": g.title, "completed": g.completed, "completed_at": g.completed_at}


@router.delete("/goals/{gid}", status_code=204)
def delete_goal(gid: int, u: User = Depends(require_roles("candidate")), db: Session = Depends(get_db)):
    g = db.get(CandidateGoal, gid)
    if not g or g.user_id != u.id:
        raise HTTPException(404, "Goal not found")
    db.delete(g)
    db.commit()


# ---- Recruiter ----
@router.get("/recruiter/candidates")
def candidates(
    q: str = "",
    u: User = Depends(require_roles("recruiter", "admin")),
    db: Session = Depends(get_db),
):
    """Only candidates who consented to share at least one completed session."""
    rows = db.execute(
        select(User, func.count(Interview.id), func.max(Interview.completed_at))
        .join(Interview, Interview.user_id == User.id)
        .where(Interview.shared_with_recruiters.is_(True), Interview.status == "completed")
        .group_by(User.id)
    ).all()
    out = []
    for c, n, latest_at in rows:
        name = c.full_name or c.email
        if q.strip() and q.strip().lower() not in name.lower():
            continue
        an = candidate_analytics(db, c.id, only_shared=True)
        res = db.scalar(select(Resume).where(Resume.user_id == c.id).order_by(Resume.id.desc()).limit(1))
        skills = (res.parsed.get("skills") or [])[:8] if res and isinstance(res.parsed, dict) else []
        out.append({
            "id": c.id,
            "name": name,
            "shared_sessions": n,
            "average_overall": an.get("average_overall"),
            "latest_session_at": latest_at,
            "resume_skills": skills,
        })
    return out


@router.get("/recruiter/candidates/{cid}")
def cand_profile(cid: int, u: User = Depends(require_roles("recruiter", "admin")), db: Session = Depends(get_db)):
    c = db.get(User, cid)
    if not c or c.role != "candidate":
        raise HTTPException(404, "Not found")
    shared_ivs = db.scalars(
        select(Interview)
        .where(Interview.user_id == cid, Interview.shared_with_recruiters.is_(True))
        .order_by(Interview.id.desc())
    ).all()
    if not shared_ivs:
        raise HTTPException(404, "Candidate has not shared any sessions")
    res = db.scalar(select(Resume).where(Resume.user_id == cid).order_by(Resume.id.desc()).limit(1))
    return {
        "id": c.id,
        "name": c.full_name or c.email,
        "resume": {
            "filename": res.filename,
            "professional_summary": res.parsed.get("professional_summary") or res.parsed.get("summary"),
            "skills": (res.parsed.get("skills") or [])[:20],
            "education": res.parsed.get("education") or [],
        } if res else None,
        "shared_interviews": [
            {
                "id": iv.id,
                "type": iv.type,
                "domain": iv.domain,
                "difficulty": iv.difficulty,
                "status": iv.status,
                "completed_at": iv.completed_at,
                "overall": iv.evaluation.overall if iv.evaluation else None,
                "rating": iv.evaluation.rating if iv.evaluation else None,
                "complete": iv.evaluation.complete if iv.evaluation else False,
            }
            for iv in shared_ivs
        ],
    }


@router.get("/recruiter/candidates/{cid}/analytics")
def cand_analytics(cid: int, u: User = Depends(require_roles("recruiter", "admin")), db: Session = Depends(get_db)):
    if not db.get(User, cid):
        raise HTTPException(404, "Not found")
    return candidate_analytics(db, cid, only_shared=True)


def _build_compare(interview_ids: list[int], db: Session) -> dict:
    rows = []
    for iid in interview_ids:
        iv = db.get(Interview, iid)
        if not iv or not iv.shared_with_recruiters or not iv.evaluation:
            raise HTTPException(404, f"Interview {iid} not available")
        e, c = iv.evaluation, db.get(User, iv.user_id)
        rows.append({
            "interview_id": iid,
            "candidate": c.full_name or c.email,
            "type": iv.type,
            "domain": iv.domain,
            "difficulty": iv.difficulty,
            "overall": e.overall,
            "rating": e.rating,
            "complete": e.complete,
            "coverage": e.coverage,
            # Exclude behavioral/gaze proxies from recruitment ranking (Milestone 4 policy)
            **{k: v["score"] for k, v in e.categories.items() if k != "confidence"},
        })
    rows.sort(key=lambda r: (r["overall"] is None, -(r["overall"] or 0)))
    for i, r in enumerate(rows, 1):
        r["rank"] = i
    return {
        "ranking": rows,
        "note": "Compare like with like: sessions differ in type, domain, difficulty, and rubric coverage. Behavioral/gaze proxies are excluded from ranking; human review is required.",
    }


@router.get("/recruiter/compare")
def compare(interview_ids: list[int] = Query(..., min_length=2, max_length=10), u: User = Depends(require_roles("recruiter", "admin")), db: Session = Depends(get_db)):
    return _build_compare(interview_ids, db)


@router.get("/recruiter/compare.pdf")
def compare_pdf(interview_ids: list[int] = Query(..., min_length=2, max_length=10), u: User = Depends(require_roles("recruiter", "admin")), db: Session = Depends(get_db)):
    res = _build_compare(interview_ids, db)
    return Response(
        reports.recruiter_compare_pdf(res["ranking"], res["note"]),
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="smarthire-recruiter-comparison.pdf"'},
    )


@router.get("/recruiter/export.csv")
def recruiter_export_csv(u: User = Depends(require_roles("recruiter", "admin")), db: Session = Depends(get_db)):
    ivs = db.scalars(
        select(Interview)
        .where(Interview.shared_with_recruiters.is_(True), Interview.status == "completed")
        .order_by(Interview.id.desc())
        .limit(200)
    ).all()
    buf = StringIO()
    w = csv.writer(buf)
    w.writerow(["interview_id", "candidate", "type", "domain", "difficulty", "overall", "rating", "complete", "completed_at"])
    for iv in ivs:
        c = db.get(User, iv.user_id)
        ev = iv.evaluation
        w.writerow([
            iv.id, c.full_name or c.email if c else "", iv.type, iv.domain, iv.difficulty,
            ev.overall if ev else "", ev.rating if ev else "", ev.complete if ev else "", iv.completed_at,
        ])
    return Response(
        buf.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="smarthire-shared-sessions.csv"'},
    )


class AssignInterviewIn(BaseModel):
    candidate_id: int
    template_id: int | None = None
    type: Literal["technical", "hr", "behavioral", "aptitude"] = "technical"
    domain: str = Field(default="general", min_length=1, max_length=60)
    difficulty: Literal["easy", "medium", "hard"] = "medium"
    num_questions: int = Field(default=5, ge=1, le=15)
    duration_minutes: int = Field(default=20, ge=5, le=90)
    scheduled_at: datetime | None = None


@router.post("/recruiter/assign", status_code=201)
def assign_interview(b: AssignInterviewIn, u: User = Depends(require_roles("recruiter", "admin")), db: Session = Depends(get_db)):
    cand = db.get(User, b.candidate_id)
    if not cand or cand.role != "candidate" or not cand.is_active:
        raise HTTPException(404, "Active candidate not found")
    itype, dom, diff, nq, dur = b.type, b.domain, b.difficulty, b.num_questions, b.duration_minutes
    if b.template_id:
        t = db.get(InterviewTemplate, b.template_id)
        if not t:
            raise HTTPException(404, "Template not found")
        itype, dom, diff, nq, dur = t.type, t.domain, t.difficulty, t.num_questions, t.duration_minutes
    qs = questions.generate(itype, dom, diff, nq, None)
    iv = Interview(
        user_id=cand.id,
        template_id=b.template_id,
        assigned_by_id=u.id,
        type=itype,
        domain=dom,
        difficulty=diff,
        current_difficulty=diff,
        num_questions=len(qs),
        duration_limit_seconds=dur * 60,
        scheduled_at=b.scheduled_at,
        questions=qs,
    )
    db.add(iv)
    db.flush()
    sched_msg = f" Scheduled for {b.scheduled_at:%Y-%m-%d %H:%M} UTC." if b.scheduled_at else ""
    notify(db, cand, "assignment", f"New {itype.title()} interview assigned", f"Recruiter {u.full_name or u.email} assigned a {diff} {dom} interview.{sched_msg}")
    audit(db, u.id, "recruiter_assign_interview", f"iv={iv.id} cand={cand.id}")
    db.commit()
    return {"id": iv.id, "candidate_id": cand.id, "type": itype, "domain": dom, "difficulty": diff, "scheduled_at": iv.scheduled_at}


class TemplateIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    type: Literal["technical", "hr", "behavioral", "aptitude"]
    domain: str = Field(min_length=1, max_length=60)
    difficulty: Literal["easy", "medium", "hard"] = "medium"
    num_questions: int = Field(default=5, ge=1, le=15)
    duration_minutes: int = Field(default=20, ge=5, le=90)


@router.post("/templates", status_code=201)
def create_template(b: TemplateIn, u: User = Depends(require_roles("recruiter", "admin")), db: Session = Depends(get_db)):
    t = InterviewTemplate(recruiter_id=u.id, **b.model_dump())
    db.add(t)
    db.commit()
    return {"id": t.id, **b.model_dump()}


@router.get("/templates")
def templates(u: User = Depends(current_user), db: Session = Depends(get_db)):
    return [
        {"id": t.id, "name": t.name, "type": t.type, "domain": t.domain, "difficulty": t.difficulty, "num_questions": t.num_questions, "duration_minutes": t.duration_minutes}
        for t in db.scalars(select(InterviewTemplate).order_by(InterviewTemplate.id.desc()))
    ]


@router.delete("/templates/{tid}", status_code=204)
def delete_template(tid: int, u: User = Depends(require_roles("recruiter", "admin")), db: Session = Depends(get_db)):
    t = db.get(InterviewTemplate, tid)
    if not t or (t.recruiter_id != u.id and u.role != "admin"):
        raise HTTPException(404, "Template not found")
    db.delete(t)
    db.commit()


@router.get("/recruiter/sessions")
def monitor(u: User = Depends(require_roles("recruiter", "admin")), db: Session = Depends(get_db)):
    """Monitor sessions: status only for shared sessions - no transcripts or media."""
    return [
        {
            "id": i.id,
            "candidate_id": i.user_id,
            "status": i.status,
            "type": i.type,
            "domain": i.domain,
            "difficulty": i.difficulty,
            "progress": f"{i.current_index}/{i.num_questions}",
            "overall": i.evaluation.overall if i.evaluation else None,
            "completed_at": i.completed_at,
        }
        for i in db.scalars(select(Interview).where(Interview.shared_with_recruiters.is_(True)).order_by(Interview.id.desc()).limit(100))
    ]


# ---- Notifications ----
@router.get("/notifications")
def my_notifications(u: User = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(Notification).where(Notification.user_id == u.id).order_by(Notification.id.desc()).limit(100))
    return [{"id": n.id, "kind": n.kind, "title": n.title, "body": n.body, "read": n.read, "created_at": n.created_at} for n in rows]


@router.post("/notifications/{nid}/read", status_code=204)
def mark_read(nid: int, u: User = Depends(current_user), db: Session = Depends(get_db)):
    n = db.get(Notification, nid)
    if not n or n.user_id != u.id:
        raise HTTPException(404, "Not found")
    n.read = True
    db.commit()


class PrefsIn(BaseModel):
    email_reminders: bool = True
    email_reports: bool = True
    email_assignments: bool = True
    practice_reminders: bool = True
    push_enabled: bool = True
    timezone: str = Field(default="UTC", max_length=64)


@router.get("/notifications/preferences")
def get_notif_prefs(u: User = Depends(current_user), db: Session = Depends(get_db)):
    p = db.scalar(select(NotificationPreference).where(NotificationPreference.user_id == u.id))
    if not p:
        return {"email_reminders": True, "email_reports": True, "email_assignments": True, "practice_reminders": True, "push_enabled": True, "timezone": "UTC"}
    return {"email_reminders": p.email_reminders, "email_reports": p.email_reports, "email_assignments": p.email_assignments, "practice_reminders": p.practice_reminders, "push_enabled": p.push_enabled, "timezone": p.timezone}


@router.put("/notifications/preferences")
def put_notif_prefs(b: PrefsIn, u: User = Depends(current_user), db: Session = Depends(get_db)):
    p = db.scalar(select(NotificationPreference).where(NotificationPreference.user_id == u.id)) or NotificationPreference(user_id=u.id)
    for k, v in b.model_dump().items():
        setattr(p, k, v)
    db.add(p)
    db.commit()
    return b.model_dump()


class DeviceTokenIn(BaseModel):
    token: str = Field(min_length=20, max_length=512)
    platform: str = Field(default="web", max_length=32)


@router.get("/notifications/fcm-config")
def get_fcm_config():
    from ..fcm import fcm_public_config
    return fcm_public_config()


@router.post("/notifications/device-token", status_code=201)
def register_device_token(b: DeviceTokenIn, u: User = Depends(current_user), db: Session = Depends(get_db)):
    now_dt = datetime.now(timezone.utc)
    existing = db.scalar(select(DeviceToken).where(DeviceToken.token == b.token))
    if existing:
        existing.user_id = u.id
        existing.platform = b.platform
        existing.is_active = True
        existing.last_seen_at = now_dt
    else:
        db.add(DeviceToken(user_id=u.id, token=b.token, platform=b.platform, is_active=True, last_seen_at=now_dt))
    db.commit()
    return {"registered": True}


@router.delete("/notifications/device-token", status_code=204)
def unregister_device_token(token: str = Query(..., min_length=10, max_length=512), u: User = Depends(current_user), db: Session = Depends(get_db)):
    dt = db.scalar(select(DeviceToken).where(DeviceToken.token == token, DeviceToken.user_id == u.id))
    if dt:
        dt.is_active = False
        db.commit()


def process_reminders(db: Session, window_minutes: int = 30) -> int:
    """Send reminders for sessions starting within the window. Run from background loop or /admin/reminders/run."""
    now = datetime.now(timezone.utc)
    n = 0
    for iv in db.scalars(select(Interview).where(Interview.status == "created", Interview.reminder_sent.is_(False), Interview.scheduled_at.is_not(None))):
        at = aware(iv.scheduled_at)
        if 0 <= (at - now).total_seconds() <= window_minutes * 60:
            user = db.get(User, iv.user_id)
            if user:
                notify(db, user, "reminder", "Interview starting soon", f"Your {iv.type} interview starts at {at:%H:%M} UTC.")
                iv.reminder_sent = True
                n += 1
    db.commit()
    return n


# ---- Admin ----
class UserCreate(BaseModel):
    email: str = Field(max_length=255)
    password: str = Field(min_length=8, max_length=128)
    full_name: str = ""
    role: Literal["candidate", "recruiter", "admin"]


@router.get("/admin/users")
def users(u: User = Depends(require_roles("admin")), db: Session = Depends(get_db)):
    return [{"id": x.id, "email": x.email, "role": x.role, "is_active": x.is_active, "full_name": x.full_name, "auth_provider": x.auth_provider, "email_verified": x.email_verified} for x in db.scalars(select(User).order_by(User.id))]


@router.post("/admin/users", status_code=201)
def create_user(b: UserCreate, u: User = Depends(require_roles("admin")), db: Session = Depends(get_db)):
    from ..security import hash_password
    if db.scalar(select(User).where(User.email == b.email.lower())):
        raise HTTPException(409, "Email exists")
    x = User(email=b.email.lower(), hashed_password=hash_password(b.password), full_name=b.full_name, role=b.role)
    db.add(x)
    audit(db, u.id, "admin_create_user", f"{x.email}:{x.role}")
    db.commit()
    return {"id": x.id, "email": x.email, "role": x.role}


class UserPatch(BaseModel):
    role: Literal["candidate", "recruiter", "admin"] | None = None
    is_active: bool | None = None


@router.patch("/admin/users/{uid}")
def patch_user(uid: int, b: UserPatch, u: User = Depends(require_roles("admin")), db: Session = Depends(get_db)):
    x = db.get(User, uid)
    if not x:
        raise HTTPException(404, "Not found")
    if x.id == u.id and (b.is_active is False or (b.role and b.role != "admin")):
        raise HTTPException(409, "Admins cannot demote or deactivate themselves")
    if b.role:
        x.role = b.role
    if b.is_active is not None:
        x.is_active = b.is_active
    audit(db, u.id, "admin_patch_user", f"{uid} {b.model_dump(exclude_none=True)}")
    db.commit()
    return {"id": x.id, "role": x.role, "is_active": x.is_active}


@router.get("/admin/analytics")
def platform_analytics(u: User = Depends(require_roles("admin")), db: Session = Depends(get_db)):
    roles = dict(db.execute(select(User.role, func.count(User.id)).group_by(User.role)).all())
    ivs = dict(db.execute(select(Interview.status, func.count(Interview.id)).group_by(Interview.status)).all())
    avg = db.scalar(select(func.avg(Evaluation.overall)))
    active_users = db.scalar(select(func.count(User.id)).where(User.is_active.is_(True))) or 0
    total_resumes = db.scalar(select(func.count(Resume.id))) or 0
    evals = db.scalars(select(Evaluation)).all()
    llm_ok = 0
    for e in evals:
        fb = e.feedback
        if isinstance(fb, str):
            try:
                fb = json.loads(fb)
            except Exception:
                fb = {}
        if isinstance(fb, dict) and fb.get("llm_available"):
            llm_ok += 1
    fallback_rate = round((len(evals) - llm_ok) / len(evals) * 100, 1) if evals else 0.0

    media_bytes = 0
    media_files = 0
    if os.path.exists(settings.media_dir):
        for root, _dirs, files in os.walk(settings.media_dir):
            for fn in files:
                media_files += 1
                try:
                    media_bytes += os.path.getsize(os.path.join(root, fn))
                except OSError:
                    pass
    db_ok = True
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        db_ok = False

    return {
        "users_by_role": roles,
        "active_users": active_users,
        "interviews_by_status": ivs,
        "average_overall": round(avg, 1) if avg is not None else None,
        "total_resumes": total_resumes,
        "total_evaluations": len(evals),
        "llm_fallback_rate_pct": fallback_rate,
        "media_storage_mb": round(media_bytes / (1024 * 1024), 2),
        "media_file_count": media_files,
        "db_ok": db_ok,
        "redis_ok": redis_ping(),
    }


@router.get("/admin/interviews")
def admin_interviews(u: User = Depends(require_roles("admin")), db: Session = Depends(get_db)):
    rows = db.scalars(select(Interview).order_by(Interview.id.desc()).limit(100)).all()
    return [
        {
            "id": i.id,
            "user_id": i.user_id,
            "type": i.type,
            "domain": i.domain,
            "difficulty": i.difficulty,
            "status": i.status,
            "progress": f"{i.current_index}/{i.num_questions}",
            "overall": i.evaluation.overall if i.evaluation else None,
            "created_at": i.created_at,
        }
        for i in rows
    ]


@router.get("/admin/audit")
def audit_log(u: User = Depends(require_roles("admin")), db: Session = Depends(get_db)):
    return [{"id": a.id, "user_id": a.user_id, "action": a.action, "detail": a.detail, "at": a.created_at} for a in db.scalars(select(AuditLog).order_by(AuditLog.id.desc()).limit(200))]


@router.get("/admin/errors")
def admin_errors(u: User = Depends(require_roles("admin")), db: Session = Depends(get_db)):
    logs = db.scalars(
        select(AuditLog)
        .where(AuditLog.action.in_(["login_failed", "login_locked", "oauth_error", "account_deleted"]))
        .order_by(AuditLog.id.desc())
        .limit(50)
    ).all()
    return [{"id": a.id, "user_id": a.user_id, "action": a.action, "detail": a.detail, "at": a.created_at} for a in logs]


class SettingIn(BaseModel):
    value: dict


@router.put("/admin/settings/{key}")
def put_setting(key: Literal["platform", "ai", "notifications"], b: SettingIn, u: User = Depends(require_roles("admin")), db: Session = Depends(get_db)):
    """Stored configuration (feature flags, preferred models, notification defaults)."""
    s = db.get(PlatformSetting, key) or PlatformSetting(key=key, value={})
    s.value = b.value
    db.add(s)
    audit(db, u.id, "admin_update_setting", key)
    db.commit()
    return {"key": key, "value": s.value}


@router.get("/admin/settings/{key}")
def get_setting(key: Literal["platform", "ai", "notifications"], u: User = Depends(require_roles("admin")), db: Session = Depends(get_db)):
    s = db.get(PlatformSetting, key)
    return {"key": key, "value": s.value if s else {}}


@router.post("/admin/media/cleanup")
def admin_media_cleanup(retention_days: int | None = None, u: User = Depends(require_roles("admin")), db: Session = Depends(get_db)):
    from ..storage import get_media_storage
    removed = get_media_storage().cleanup_expired(retention_days)
    audit(db, u.id, "admin_media_cleanup", f"removed={removed}")
    db.commit()
    return {"removed_directories": removed}


@router.post("/admin/reminders/run")
def run_reminders(u: User = Depends(require_roles("admin")), db: Session = Depends(get_db)):
    return {"sent": process_reminders(db)}


@router.post("/admin/tokens/cleanup")
def admin_token_cleanup(u: User = Depends(require_roles("admin")), db: Session = Depends(get_db)):
    from ..security import cleanup_expired_tokens
    return cleanup_expired_tokens(db)
