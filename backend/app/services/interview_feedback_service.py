import json
import textwrap
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.feedback import InterviewFeedback
from app.models.job import JobApplication, JobPosting
from app.models.user import User, UserRole


CATEGORIES: List[Tuple[str, str]] = [
    ("technical_knowledge", "Technical Knowledge"),
    ("communication", "Communication"),
    ("problem_solving", "Problem Solving"),
    ("domain_knowledge", "Domain Knowledge"),
    ("project_understanding", "Project Understanding"),
]

VALID_RECOMMENDATIONS = [
    "Strong Hire",
    "Hire",
    "Neutral",
    "No Hire",
    "Strong No Hire",
]


def _safe_str_list(raw: Optional[str]) -> List[str]:
    if not raw:
        return []
    try:
        data = json.loads(raw)
        if isinstance(data, list):
            return [str(item).strip() for item in data if str(item).strip()]
    except Exception:
        pass
    return [line.strip() for line in str(raw).splitlines() if line.strip()]


def _pdf_escape(text: str) -> str:
    safe = (
        str(text or "")
        .replace("\u2014", "-")
        .replace("\u2013", "-")
        .replace("\u2022", "*")
        .replace("\u2019", "'")
        .replace("\u2018", "'")
        .replace("\u201c", '"')
        .replace("\u201d", '"')
    )
    safe = safe.encode("latin-1", "replace").decode("latin-1")
    return safe.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


class InterviewFeedbackService:
    """
    Business logic, strict recruitment-process authorization, consolidated reporting,
    and zero-dependency PDF export for the Interview Feedback Management System.
    """

    @staticmethod
    def ensure_recruiter_access(
        db: Session,
        current_user: User,
        candidate_id: str,
        job_id: Optional[str] = None,
        application_id: Optional[str] = None,
    ) -> Tuple[User, Optional[JobPosting], Optional[JobApplication]]:
        """
        Ensures that only authorized recruiters (or admins) can access or submit
        feedback for candidates associated with their recruitment process.
        """
        role_val = current_user.role.value if hasattr(current_user.role, "value") else str(current_user.role)
        if role_val not in (UserRole.RECRUITER.value, UserRole.ADMIN.value):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only recruiters or admins can access interview feedback.",
            )

        candidate = db.query(User).filter(User.id == candidate_id).first()
        if not candidate:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Candidate not found.",
            )

        is_admin = role_val == UserRole.ADMIN.value
        app_row: Optional[JobApplication] = None
        job: Optional[JobPosting] = None

        if application_id:
            app_row = db.query(JobApplication).filter(JobApplication.id == application_id).first()
            if not app_row:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Job application not found.",
                )
            if app_row.user_id != candidate_id:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Application does not belong to the specified candidate.",
                )
            job = db.query(JobPosting).filter(JobPosting.id == app_row.job_id).first()
            if not job_id and job:
                job_id = job.id

        if job_id and not job:
            job = db.query(JobPosting).filter(JobPosting.id == job_id).first()
            if not job:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Job posting not found.",
                )

        if not is_admin:
            if job is not None:
                # Recruiter must own the job posting (or have been explicitly assigned via prior feedback)
                owns_job = job.recruiter_id == current_user.id
                has_prior_fb = (
                    db.query(InterviewFeedback)
                    .filter(
                        InterviewFeedback.candidate_id == candidate_id,
                        InterviewFeedback.job_id == job.id,
                        InterviewFeedback.interviewer_id == current_user.id,
                    )
                    .first()
                    is not None
                )
                if not owns_job and not has_prior_fb:
                    raise HTTPException(
                        status_code=status.HTTP_403_FORBIDDEN,
                        detail="You are not authorized to access feedback for a candidate outside your job postings.",
                    )
            else:
                # No specific job given: candidate must have applied to a job owned by this recruiter
                # or this recruiter must already be an interviewer on record for this candidate
                owned_job_ids = [
                    r[0]
                    for r in db.query(JobPosting.id)
                    .filter(JobPosting.recruiter_id == current_user.id)
                    .all()
                ]
                linked_app = None
                if owned_job_ids:
                    linked_app = (
                        db.query(JobApplication)
                        .filter(
                            JobApplication.user_id == candidate_id,
                            JobApplication.job_id.in_(owned_job_ids),
                        )
                        .first()
                    )
                if linked_app is not None:
                    app_row = linked_app
                    job = db.query(JobPosting).filter(JobPosting.id == linked_app.job_id).first()
                else:
                    has_prior_fb = (
                        db.query(InterviewFeedback)
                        .filter(
                            InterviewFeedback.candidate_id == candidate_id,
                            InterviewFeedback.interviewer_id == current_user.id,
                        )
                        .first()
                        is not None
                    )
                    if not has_prior_fb:
                        raise HTTPException(
                            status_code=status.HTTP_403_FORBIDDEN,
                            detail="You are not authorized to access feedback for this candidate.",
                        )

        return candidate, job, app_row

    @staticmethod
    def compute_overall(
        technical_knowledge: int,
        communication: int,
        problem_solving: int,
        domain_knowledge: int,
        project_understanding: int,
    ) -> float:
        total = (
            technical_knowledge
            + communication
            + problem_solving
            + domain_knowledge
            + project_understanding
        )
        return round(total / 5.0, 2)

    @staticmethod
    def serialize_feedback(db: Session, fb: InterviewFeedback) -> Dict[str, Any]:
        interviewer = db.query(User).filter(User.id == fb.interviewer_id).first() if fb.interviewer_id else None
        candidate = db.query(User).filter(User.id == fb.candidate_id).first()
        job = db.query(JobPosting).filter(JobPosting.id == fb.job_id).first() if fb.job_id else None

        return {
            "id": fb.id,
            "candidate_id": fb.candidate_id,
            "candidate_name": candidate.full_name or candidate.email if candidate else "Candidate",
            "candidate_email": candidate.email if candidate else "",
            "interviewer_id": fb.interviewer_id,
            "interviewer_name": (interviewer.full_name or interviewer.email) if interviewer else "Former Interviewer",
            "interviewer_email": interviewer.email if interviewer else "",
            "job_id": fb.job_id,
            "job_title": job.title if job else "General Interview",
            "application_id": fb.application_id,
            "interview_round": fb.interview_round,
            "recommendation": fb.recommendation,
            "scores": {
                "technical_knowledge": fb.technical_knowledge,
                "communication": fb.communication,
                "problem_solving": fb.problem_solving,
                "domain_knowledge": fb.domain_knowledge,
                "project_understanding": fb.project_understanding,
            },
            "overall_score": round(float(fb.overall_score), 2),
            "observations": fb.observations or "",
            "strengths": _safe_str_list(fb.strengths),
            "improvement_areas": _safe_str_list(fb.improvement_areas),
            "created_at": fb.created_at.isoformat() if fb.created_at else None,
            "updated_at": fb.updated_at.isoformat() if fb.updated_at else None,
        }

    @classmethod
    def build_consolidated_report(
        cls,
        db: Session,
        candidate: User,
        feedbacks: List[InterviewFeedback],
        job: Optional[JobPosting] = None,
    ) -> Dict[str, Any]:
        serialized = [cls.serialize_feedback(db, fb) for fb in feedbacks]
        total_reviews = len(serialized)

        category_summary: Dict[str, Dict[str, Any]] = {}
        for key, label in CATEGORIES:
            vals = [item["scores"][key] for item in serialized]
            if vals:
                category_summary[key] = {
                    "label": label,
                    "average": round(sum(vals) / len(vals), 2),
                    "min": min(vals),
                    "max": max(vals),
                    "count": len(vals),
                }
            else:
                category_summary[key] = {
                    "label": label,
                    "average": None,
                    "min": None,
                    "max": None,
                    "count": 0,
                }

        overall_vals = [item["overall_score"] for item in serialized]
        consolidated_avg = round(sum(overall_vals) / len(overall_vals), 2) if overall_vals else None
        consolidated_pct = round(consolidated_avg * 10.0, 1) if consolidated_avg is not None else None

        rec_counts = {rec: 0 for rec in VALID_RECOMMENDATIONS}
        for item in serialized:
            rec = item["recommendation"]
            rec_counts[rec] = rec_counts.get(rec, 0) + 1

        # Deduplicated strengths & improvement areas while preserving order
        all_strengths: List[str] = []
        seen_s = set()
        all_improvements: List[str] = []
        seen_i = set()
        for item in serialized:
            for s in item["strengths"]:
                norm = s.lower()
                if norm not in seen_s:
                    seen_s.add(norm)
                    all_strengths.append(s)
            for imp in item["improvement_areas"]:
                norm = imp.lower()
                if norm not in seen_i:
                    seen_i.add(norm)
                    all_improvements.append(imp)

        unique_interviewers = list({item["interviewer_id"] for item in serialized if item["interviewer_id"]})

        if consolidated_avg is None:
            rating_band = "No Feedback Yet"
        elif consolidated_avg >= 8.5:
            rating_band = "Excellent"
        elif consolidated_avg >= 7.0:
            rating_band = "Strong"
        elif consolidated_avg >= 5.5:
            rating_band = "Average"
        elif consolidated_avg >= 4.0:
            rating_band = "Below Average"
        else:
            rating_band = "Needs Significant Improvement"

        return {
            "candidate": {
                "id": candidate.id,
                "name": candidate.full_name or candidate.email,
                "email": candidate.email,
            },
            "job": {
                "id": job.id,
                "title": job.title,
                "company": job.company,
            } if job else None,
            "total_submissions": total_reviews,
            "unique_interviewers": len(unique_interviewers),
            "consolidated_score": consolidated_avg,
            "consolidated_percentage": consolidated_pct,
            "rating_band": rating_band,
            "category_averages": category_summary,
            "recommendation_breakdown": rec_counts,
            "consolidated_strengths": all_strengths,
            "consolidated_improvement_areas": all_improvements,
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "previous_feedback": serialized,
        }

    @classmethod
    def build_feedback_pdf(cls, report: Dict[str, Any]) -> bytes:
        """
        Generates a multi-page zero-dependency PDF 1.4 Consolidated Interview Feedback Report.
        """
        cand = report.get("candidate") or {}
        job = report.get("job")
        lines: List[Tuple[str, int, bool]] = []

        def add(txt: str, size: int = 9, bold: bool = False, width: int = 90):
            if not txt:
                lines.append(("", size, bold))
                return
            for part in textwrap.wrap(str(txt), width=width) or [str(txt)]:
                lines.append((part, size, bold))

        add("SMARTHIRE AI - CONSOLIDATED INTERVIEW FEEDBACK REPORT", size=13, bold=True, width=64)
        add(f"Candidate: {cand.get('name', 'Unknown')} ({cand.get('email', '')})", size=10, bold=True)
        if job:
            add(f"Job Posting: {job.get('title', '')} | {job.get('company', '')}", size=9)
        add(f"Generated At: {report.get('generated_at', '')[:19].replace('T', ' ')} UTC", size=8)
        add("")

        add("CONSOLIDATED SUMMARY", size=11, bold=True)
        score_str = f"{report['consolidated_score']}/10 ({report['consolidated_percentage']}%)" if report.get("consolidated_score") is not None else "N/A"
        add(f"Overall Average Score: {score_str} | Rating: {report.get('rating_band', 'N/A')}", size=9, bold=True)
        add(f"Total Submissions: {report.get('total_submissions', 0)} | Independent Interviewers: {report.get('unique_interviewers', 0)}", size=9)
        add("")

        add("CATEGORY SCORE AVERAGES (1 - 10 SCALE)", size=11, bold=True)
        for key, label in CATEGORIES:
            cat = (report.get("category_averages") or {}).get(key) or {}
            if cat.get("average") is not None:
                add(f"- {label}: Avg {cat['average']}/10 (Min {cat['min']}, Max {cat['max']}, n={cat['count']})", size=9)
            else:
                add(f"- {label}: No scores recorded", size=9)
        add("")

        rec_bd = report.get("recommendation_breakdown") or {}
        rec_summary = ", ".join(f"{k}: {v}" for k, v in rec_bd.items() if v > 0) or "None"
        add(f"Recommendations: {rec_summary}", size=9, bold=True)
        add("")

        add("CONSOLIDATED STRENGTHS", size=10, bold=True)
        for s in report.get("consolidated_strengths") or ["None recorded"]:
            add(f"* {s}", size=9)
        add("")

        add("CONSOLIDATED IMPROVEMENT AREAS", size=10, bold=True)
        for imp in report.get("consolidated_improvement_areas") or ["None recorded"]:
            add(f"* {imp}", size=9)
        add("")

        add("INDIVIDUAL INTERVIEWER FEEDBACK HISTORY", size=11, bold=True)
        previous = report.get("previous_feedback") or []
        if not previous:
            add("No interview feedback submissions recorded yet.", size=9)
        for idx, fb in enumerate(previous, 1):
            sc = fb.get("scores") or {}
            add(
                f"{idx}. {fb.get('interviewer_name')} | Round: {fb.get('interview_round')} | "
                f"Overall: {fb.get('overall_score')}/10 | Rec: {fb.get('recommendation')}",
                size=9,
                bold=True,
                width=92,
            )
            add(
                f"   Tech: {sc.get('technical_knowledge')}/10 | Comm: {sc.get('communication')}/10 | "
                f"Problem Solving: {sc.get('problem_solving')}/10 | Domain: {sc.get('domain_knowledge')}/10 | "
                f"Projects: {sc.get('project_understanding')}/10",
                size=8,
                width=100,
            )
            if fb.get("observations"):
                add(f"   Observations: {fb.get('observations')}", size=8, width=96)
            if fb.get("strengths"):
                add(f"   Strengths: {', '.join(fb.get('strengths'))}", size=8, width=96)
            if fb.get("improvement_areas"):
                add(f"   Improvement Areas: {', '.join(fb.get('improvement_areas'))}", size=8, width=96)
            add("")

        # Paginate cleanly into PDF 1.4 objects
        page_height = 792
        margin_top = 744
        margin_bottom = 48
        pages_streams: List[str] = []
        current_cmds: List[str] = []
        y = margin_top

        for text, size, bold in lines:
            leading = size + 4
            if y - leading < margin_bottom:
                pages_streams.append("\n".join(current_cmds))
                current_cmds = []
                y = margin_top
            if text:
                font = "/F2" if bold else "/F1"
                current_cmds.append(f"BT {font} {size} Tf 48 {y} Td ({_pdf_escape(text)}) Tj ET")
            y -= leading
        if current_cmds or not pages_streams:
            pages_streams.append("\n".join(current_cmds))

        # Build objects: 1=Catalog, 2=Pages, 3=F1(Helvetica), 4=F2(Helvetica-Bold), then Page+Content pairs
        objects: List[bytes] = []
        objects.append(b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n")
        kids_refs = " ".join(f"{5 + i * 2} 0 R" for i in range(len(pages_streams)))
        objects.append(f"2 0 obj\n<< /Type /Pages /Kids [{kids_refs}] /Count {len(pages_streams)} >>\nendobj\n".encode("latin-1"))
        objects.append(b"3 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n")
        objects.append(b"4 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>\nendobj\n")

        for i, stream_str in enumerate(pages_streams):
            page_num = 5 + i * 2
            content_num = page_num + 1
            stream_bytes = stream_str.encode("latin-1", "replace")
            objects.append(
                f"{page_num} 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 {page_height}] "
                f"/Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> /Contents {content_num} 0 R >>\nendobj\n".encode("latin-1")
            )
            objects.append(
                f"{content_num} 0 obj\n<< /Length {len(stream_bytes)} >>\nstream\n".encode("latin-1")
                + stream_bytes
                + b"\nendstream\nendobj\n"
            )

        out = bytearray(b"%PDF-1.4\n")
        offsets: List[int] = [0]
        for obj in objects:
            offsets.append(len(out))
            out.extend(obj)
        xref_pos = len(out)
        out.extend(f"xref\n0 {len(offsets)}\n".encode("latin-1"))
        out.extend(b"0000000000 65535 f \n")
        for off in offsets[1:]:
            out.extend(f"{off:010d} 00000 n \n".encode("latin-1"))
        out.extend(
            f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("latin-1")
        )
        return bytes(out)
