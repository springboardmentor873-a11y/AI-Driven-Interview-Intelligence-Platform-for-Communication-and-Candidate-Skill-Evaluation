import json
import textwrap
from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session

from app.models.user import User
from app.models.resume import Resume
from app.models.profile import CandidateProfile
from app.models.job import JobPosting, JobApplication
from app.services.job_matching_service import JobMatchingService
from app.services.performance_analytics_service import PerformanceAnalyticsService


def _jload(raw: Optional[str], default):
    if not raw:
        return default
    try:
        return json.loads(raw)
    except Exception:
        return default


def _pdf_escape(text: str) -> str:
    safe = (text or "").encode("latin-1", errors="replace").decode("latin-1")
    return safe.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


class CandidateComparisonService:
    """
    Compares up to 4 candidates applying for the same job using ONLY actual database records.
    Never invents qualifications, clearly marks unavailable data, and never makes automated hiring decisions.
    """

    @classmethod
    def build_comparison(cls, db: Session, job: JobPosting, candidate_ids: List[str]) -> Dict[str, Any]:
        req_skills: List[str] = [str(s).strip() for s in _jload(job.required_skills, []) if str(s).strip()]
        entries: List[Dict[str, Any]] = []

        for cid in candidate_ids:
            user = db.query(User).filter(User.id == cid).first()
            if not user:
                continue

            app_row = (
                db.query(JobApplication)
                .filter(JobApplication.job_id == job.id, JobApplication.user_id == cid)
                .first()
            )
            resume = (
                db.query(Resume)
                .filter(Resume.user_id == cid)
                .order_by(Resume.is_primary.desc(), Resume.uploaded_at.desc())
                .first()
            )
            profile = db.query(CandidateProfile).filter(CandidateProfile.user_id == cid).first()
            cand_ctx = JobMatchingService.get_candidate_context(db, cid)
            match = JobMatchingService.score_job(cand_ctx, job)
            perf = PerformanceAnalyticsService.build_candidate_report(db, cid)

            # Actual resume details
            ats_score = float(resume.ats_score) if (resume and resume.ats_score and resume.ats_score > 0) else None
            edu_items = _jload(resume.education, []) if resume else []
            education = (
                "; ".join((e.get("degree") or e.get("raw_line") or "")[:90] for e in edu_items[:2])
                if edu_items
                else (profile.education if (profile and profile.education) else None)
            )
            proj_items = _jload(resume.projects, []) if resume else []
            projects_summary = [p.get("title", "Project") for p in proj_items[:3]] if proj_items else []
            cert_items = _jload(resume.certifications, []) if resume else []

            # Interview scores (strictly from real completed evaluated interviews)
            cs = perf.get("category_scores") or {}
            has_eval = bool(perf.get("completed_interviews", 0) > 0 and cs)
            tech_interview = cs.get("technical_knowledge") if has_eval else None
            comm_assessment = cs.get("communication_skills") if has_eval else None

            skill_match_pct = (
                round((len(match["matching_skills"]) / len(req_skills)) * 100.0, 1)
                if req_skills
                else None
            )

            entries.append({
                "candidate_id": user.id,
                "candidate_name": user.full_name or user.email,
                "candidate_email": user.email,
                "application_id": app_row.id if app_row else None,
                "application_stage": app_row.status if app_row else "Not applied",
                "compatibility_score": match["compatibility_score"],
                "ats_score": ats_score,
                "skill_match_pct": skill_match_pct,
                "matching_skills": match["matching_skills"],
                "missing_skills": match["missing_skills"],
                "experience_years": cand_ctx.get("experience_years") if cand_ctx.get("experience_years", 0) > 0 else None,
                "experience_level": cand_ctx.get("experience_level"),
                "education": education or "Not available",
                "projects": projects_summary,
                "projects_display": ", ".join(projects_summary) if projects_summary else "Not available",
                "certifications": cert_items,
                "certifications_display": ", ".join(cert_items) if cert_items else "Not available",
                "technical_interview_score": tech_interview,
                "communication_score": comm_assessment,
                "coding_assessment_score": None,
                "coding_assessment_status": "Not available",
                "completed_interviews": perf.get("completed_interviews", 0),
                "unavailable_fields": [
                    name for name, val in [
                        ("ATS Resume Score", ats_score),
                        ("Education", education),
                        ("Projects", projects_summary or None),
                        ("Certifications", cert_items or None),
                        ("Technical Interview Score", tech_interview),
                        ("Communication Assessment", comm_assessment),
                        ("Coding Assessment", None),
                    ] if not val
                ],
            })

        summary_text = cls._build_evidence_summary(job, entries)
        return {
            "job": {
                "id": job.id,
                "title": job.title,
                "company": job.company,
                "location": job.location,
                "required_skills": req_skills,
                "education_required": job.education_required,
                "experience_range": f"{job.experience_min_years}–{job.experience_max_years} yrs",
            },
            "candidates_count": len(entries),
            "candidates": entries,
            "comparison_summary": summary_text,
            "disclaimer": "Informational evidence-based comparison only. SmartHire AI does not automatically make hiring decisions.",
        }

    @staticmethod
    def _build_evidence_summary(job: JobPosting, entries: List[Dict[str, Any]]) -> str:
        if not entries:
            return "No candidate records were found for comparison."
        lines: List[str] = [
            f"Comparison for '{job.title}' at {job.company} across {len(entries)} candidate(s) based strictly on available platform records:"
        ]
        for e in entries:
            parts = []
            parts.append(f"Compatibility {e['compatibility_score']}%")
            if e["ats_score"] is not None:
                parts.append(f"ATS {round(e['ats_score'])}/100")
            else:
                parts.append("ATS not available")
            if e["matching_skills"]:
                parts.append(f"matches {len(e['matching_skills'])} required skill(s) ({', '.join(e['matching_skills'][:4])})")
            if e["missing_skills"]:
                parts.append(f"missing {len(e['missing_skills'])} ({', '.join(e['missing_skills'][:3])})")
            if e["technical_interview_score"] is not None:
                parts.append(f"Technical Interview {e['technical_interview_score']}/100")
            if e["communication_score"] is not None:
                parts.append(f"Communication {e['communication_score']}/100")
            lines.append(f"- {e['candidate_name']}: " + "; ".join(parts) + ".")

        with_ats = [e for e in entries if e["ats_score"] is not None]
        if len(with_ats) >= 2:
            top_ats = max(with_ats, key=lambda x: x["ats_score"])
            lines.append(f"Highest recorded ATS score: {top_ats['candidate_name']} ({round(top_ats['ats_score'])}/100).")
        with_tech = [e for e in entries if e["technical_interview_score"] is not None]
        if len(with_tech) >= 2:
            top_tech = max(with_tech, key=lambda x: x["technical_interview_score"])
            lines.append(f"Highest recorded Technical Interview score: {top_tech['candidate_name']} ({top_tech['technical_interview_score']}/100).")

        lines.append("Note: Final evaluation and hiring decisions remain solely with the recruiter.")
        return " ".join(lines)

    @classmethod
    def build_comparison_pdf(cls, comparison: Dict[str, Any]) -> bytes:
        """Generates a clean, zero-dependency PDF 1.4 Candidate Comparison Report."""
        job = comparison.get("job") or {}
        cands = comparison.get("candidates") or []
        doc_lines: List[tuple] = []

        def add(txt: str, size: int = 9, bold: bool = False, width: int = 92):
            if not txt:
                doc_lines.append(("", size, bold))
                return
            for part in textwrap.wrap(str(txt), width=width) or [str(txt)]:
                doc_lines.append((part, size, bold))

        add("SMARTHIRE AI - CANDIDATE COMPARISON REPORT", size=14, bold=True, width=65)
        add(f"Job: {job.get('title', '')} | {job.get('company', '')} ({job.get('location', '')})", size=10, bold=True)
        add(f"Required Skills: {', '.join(job.get('required_skills') or []) or 'None specified'}", size=9)
        add(f"Experience Range: {job.get('experience_range', 'N/A')} | Education: {job.get('education_required', 'N/A')}", size=9)
        add("")
        add("EVIDENCE-BASED SUMMARY", size=11, bold=True)
        add(comparison.get("comparison_summary", ""), size=9)
        add("")

        for idx, c in enumerate(cands, 1):
            add(f"CANDIDATE {idx}: {c['candidate_name']} ({c['candidate_email']})", size=10, bold=True)
            add(f"Stage: {c['application_stage']} | Compatibility: {c['compatibility_score']}%", size=9)
            add(f"ATS Score: {round(c['ats_score']) if c['ats_score'] is not None else 'Not available'} | Experience: {c['experience_years'] if c['experience_years'] is not None else 'Not available'} yrs", size=9)
            add(f"Matching Skills: {', '.join(c['matching_skills']) or 'None'}", size=9)
            add(f"Missing Skills: {', '.join(c['missing_skills']) or 'None'}", size=9)
            add(f"Education: {c['education']}", size=9)
            add(f"Projects: {c['projects_display']}", size=9)
            add(f"Certifications: {c['certifications_display']}", size=9)
            tech_txt = f"{c['technical_interview_score']}/100" if c["technical_interview_score"] is not None else "Not available"
            comm_txt = f"{c['communication_score']}/100" if c["communication_score"] is not None else "Not available"
            add(f"Technical Interview: {tech_txt} | Communication: {comm_txt} | Coding Assessment: Not available", size=9)
            add("")

        add(comparison.get("disclaimer", ""), size=8, bold=False)

        pages: List[List[tuple]] = [[]]
        y = 750
        for item in doc_lines:
            lh = 18 if item[1] >= 13 else (14 if item[1] >= 10 else (8 if item[0] == "" else 12))
            if y - lh < 48:
                pages.append([])
                y = 750
            pages[-1].append((item[0], item[1], item[2], y))
            y -= lh

        objects: List[bytes] = []
        kids = " ".join(f"{5 + 2*i} 0 R" for i in range(len(pages)))
        objects.append(b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n")
        objects.append(f"2 0 obj\n<< /Type /Pages /Kids [{kids}] /Count {len(pages)} >>\nendobj\n".encode("latin-1"))
        objects.append(b"3 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n")
        objects.append(b"4 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>\nendobj\n")

        for i, plines in enumerate(pages):
            pnum = 5 + 2 * i
            cnum = 6 + 2 * i
            ops = []
            for t, sz, bld, yy in plines:
                if not t:
                    continue
                fref = "/F2" if bld else "/F1"
                ops.append(f"BT {fref} {sz} Tf 48 {yy} Td ({_pdf_escape(t)}) Tj ET")
            stream = "\n".join(ops).encode("latin-1", errors="replace")
            objects.append(
                f"{pnum} 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
                f"/Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> /Contents {cnum} 0 R >>\nendobj\n".encode("latin-1")
            )
            objects.append(
                f"{cnum} 0 obj\n<< /Length {len(stream)} >>\nstream\n".encode("latin-1")
                + stream
                + b"\nendstream\nendobj\n"
            )

        out = bytearray(b"%PDF-1.4\n")
        offsets = [0]
        for obj in objects:
            offsets.append(len(out))
            out.extend(obj)
        xref = len(out)
        out.extend(f"xref\n0 {len(offsets)}\n".encode("latin-1"))
        out.extend(b"0000000000 65535 f \n")
        for off in offsets[1:]:
            out.extend(f"{off:010d} 00000 n \n".encode("latin-1"))
        out.extend(f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode("latin-1"))
        return bytes(out)
