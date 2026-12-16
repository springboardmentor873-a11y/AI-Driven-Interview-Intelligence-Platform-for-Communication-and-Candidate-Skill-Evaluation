from .models import Answer, InterviewSession, Question, Resume, User


def iso(dt):
    return dt.isoformat() if dt else None


def user_out(u: User) -> dict:
    return {"id": u.id, "email": u.email, "name": u.name, "role": u.role, "is_active": u.is_active,
            "auth_provider": u.auth_provider, "has_password": bool(u.hashed_password), "created_at": iso(u.created_at), "last_login": iso(u.last_login)}


def resume_out(r: Resume, full: bool = False) -> dict:
    d = {"id": r.id, "filename": r.filename, "candidate_name": r.candidate_name, "skills": r.skills,
         "technologies": r.technologies, "education": r.education, "experience": r.experience,
         "experience_years": r.experience_years, "primary_domain": r.primary_domain, "summary": r.summary,
         "parser": r.parser, "created_at": iso(r.created_at)}
    if full:
        d["text"] = r.text
    return d


def answer_out(a: Answer | None) -> dict | None:
    if not a:
        return None
    return {"id": a.id, "status": a.status, "attempt_no": a.attempt_no, "transcript": a.transcript,
            "transcript_source": a.transcript_source, "duration_sec": a.duration_sec, "words": a.words or [],
            "speech_metrics": a.speech_metrics, "vision_metrics": a.vision_metrics, "judged": a.judged,
            "scores": a.scores, "feedback": a.feedback, "provider_log": a.provider_log,
            "low_confidence": a.low_confidence, "created_at": iso(a.created_at)}


def question_out(q: Question, reveal: bool = False) -> dict:
    d = {"id": q.id, "order": q.order, "text": q.text, "category": q.category, "skill": q.skill,
         "difficulty": q.difficulty, "time_limit_sec": q.time_limit_sec, "is_followup": q.is_followup,
         "parent_id": q.parent_id,
         "answered": q.answer is not None and q.answer.status != "recording",
         "answer_status": q.answer.status if q.answer is not None else None}
    if reveal:
        d.update({"expected_keywords": q.expected_keywords, "ideal_answer": q.ideal_answer,
                  "correct_answer": q.correct_answer, "answer": answer_out(q.answer)})
    return d


def session_out(s: InterviewSession, with_questions: bool = False, reveal: bool = False) -> dict:
    d = {"id": s.id, "user_id": s.user_id, "title": s.title, "interview_type": s.interview_type, "domain": s.domain,
         "difficulty": s.difficulty, "status": s.status, "adaptive": s.adaptive,
         "time_per_question": s.time_per_question, "resume_id": s.resume_id, "template_id": s.template_id,
         "scheduled_at": iso(s.scheduled_at), "started_at": iso(s.started_at), "completed_at": iso(s.completed_at),
         "created_at": iso(s.created_at), "mode": s.mode, "report_status": s.report_status,
         "consented": s.consent_at is not None,
         "scores": {"communication": s.communication_score, "confidence": s.confidence_score,
                    "technical": s.technical_score, "professionalism": s.professionalism_score,
                    "overall": s.overall_score, "rating": s.rating},
         "question_count": len(s.questions)}
    if with_questions:
        d["questions"] = [question_out(q, reveal) for q in s.questions]
    return d
