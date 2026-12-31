import json
import re
import textwrap
import uuid
from typing import Any, Dict, List, Optional

from app.services.resume_parser_service import ROLE_SIGNALS, ResumeParserService

# Action-verb upgrade map (rewrites passive phrasing WITHOUT inventing facts or fake metrics)
WEAK_STARTER_REPLACEMENTS = [
    (re.compile(r"^(?:worked on|helped with|assisted with|responsible for|did)\s+", re.IGNORECASE), "Contributed to "),
    (re.compile(r"^(?:made|created)\s+", re.IGNORECASE), "Engineered and delivered "),
    (re.compile(r"^(?:used)\s+", re.IGNORECASE), "Applied "),
    (re.compile(r"^(?:fixed|resolved)\s+", re.IGNORECASE), "Diagnosed and resolved "),
    (re.compile(r"^(?:improved)\s+", re.IGNORECASE), "Streamlined and improved "),
    (re.compile(r"^(?:built)\s+", re.IGNORECASE), "Designed and built "),
]


def _rewrite_bullet_truthfully(bullet: str) -> str:
    """
    Strengthens passive phrasing into clear, achievement-oriented wording
    strictly preserving original facts (never invents metrics, employers, or technologies).
    """
    clean = re.sub(r"^[•\-\*▪◦]\s*", "", (bullet or "").strip()).strip()
    if not clean:
        return ""
    rewritten = clean
    for pat, repl in WEAK_STARTER_REPLACEMENTS:
        if pat.search(rewritten):
            rewritten = pat.sub(repl, rewritten, count=1)
            break
    else:
        if rewritten[0].islower():
            rewritten = rewritten[0].upper() + rewritten[1:]
    if not rewritten.endswith("."):
        rewritten += "."
    return rewritten


def _pdf_escape(text: str) -> str:
    safe = (text or "").encode("latin-1", errors="replace").decode("latin-1")
    return safe.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


class ResumeImprovementService:
    """
    AI-Powered Resume Improvement Assistant:
    - Analyzes actual parsed resume content & ATS breakdown.
    - Identifies weak sections and missing keywords for the chosen target role.
    - Generates truthful before-and-after rewrite suggestions without inventing
      experience, certifications, metrics, or achievements.
    - Generates a clean, downloadable improved PDF applying ONLY accepted/edited suggestions.
    """

    @classmethod
    def generate_suggestions(
        cls,
        parsed_text: str,
        skills_dict: Dict[str, Any],
        education_items: List[Dict[str, Any]],
        project_items: List[Dict[str, Any]],
        cert_items: List[str],
        analysis: Dict[str, Any],
        target_role: Optional[str] = None,
    ) -> Dict[str, Any]:
        # Re-run deterministic ATS analysis against target_role so weak sections & keywords stay exact
        fresh = ResumeParserService.extract_skills_and_entities(
            parsed_text or "",
            page_count=int(analysis.get("page_count") or 1),
            target_role=target_role,
        )
        bd = fresh.get("ats_breakdown") or {}
        effective_role = bd.get("domain") or fresh.get("detected_role") or "Full Stack Engineer"
        missing_keywords = bd.get("missing_keywords") or []

        # Weak sections from actual ATS categories scoring < 80%
        weak_sections: List[Dict[str, Any]] = []
        for cat in bd.get("categories") or []:
            pct = float(cat.get("percentage") or 0)
            if pct < 80:
                weak_sections.append({
                    "section": cat.get("label"),
                    "score": cat.get("score"),
                    "max_score": cat.get("max_score"),
                    "percentage": pct,
                    "reason": cat.get("reason") or "",
                })

        suggestions: List[Dict[str, Any]] = []

        # 1. Professional Summary Suggestion
        orig_summary = (analysis.get("summary") or fresh.get("summary") or "").strip()
        actual_skills = skills_dict.get("all_skills") or fresh.get("skills", {}).get("all_skills", [])
        top_skills_str = ", ".join(actual_skills[:5]) if actual_skills else "software development"
        exp_yrs = fresh.get("experience_years") or 0.0
        exp_phrase = f" with {exp_yrs:g} years of experience" if exp_yrs >= 1 else ""
        if orig_summary:
            improved_summary = (
                f"{effective_role}{exp_phrase} specializing in {top_skills_str}. "
                f"{orig_summary.rstrip('.')}."
            )
            reason = "Places your target domain and verified technical skills upfront for stronger recruiter and ATS readability."
        else:
            improved_summary = (
                f"{effective_role}{exp_phrase} focused on {top_skills_str}, committed to building reliable, "
                f"maintainable solutions."
            )
            reason = "Adds a concise Professional Summary grounded strictly in your extracted skills and domain."
        suggestions.append({
            "id": f"sug-{uuid.uuid4().hex[:8]}",
            "section": "summary",
            "title": "Strengthen Professional Summary",
            "before_text": orig_summary or "(No professional summary section detected)",
            "after_text": improved_summary,
            "reason": reason,
            "status": "pending",
            "edited_text": None,
        })

        # 2. Skills Section / Missing Keywords Suggestion (never claims candidate already has them)
        if missing_keywords:
            before_sk = ", ".join(actual_skills[:12]) if actual_skills else "(No skills listed)"
            suggestions.append({
                "id": f"sug-{uuid.uuid4().hex[:8]}",
                "section": "skills",
                "title": f"Review Missing Keywords for {effective_role}",
                "before_text": before_sk,
                "after_text": before_sk + " (Consider adding ONLY if you have real experience with: " + ", ".join(missing_keywords[:6]) + ")",
                "reason": (
                    f"These keywords commonly appear in {effective_role} descriptions. "
                    f"Edit this suggestion to keep ONLY technologies you genuinely know—do not add skills you have not used."
                ),
                "status": "pending",
                "edited_text": None,
            })

        # 3. Work Experience / Internship Bullet Rewrites (truthful phrasing only)
        all_exp = (analysis.get("work_experience") or []) + (analysis.get("internships") or [])
        for entry in all_exp[:3]:
            role_title = (entry.get("title") or "Experience").strip()
            details = entry.get("details") or []
            for bullet in details[:2]:
                rewritten = _rewrite_bullet_truthfully(bullet)
                if rewritten and rewritten.lower() != bullet.strip().lower().rstrip(".") + ".":
                    reason = "Upgrades passive phrasing to a stronger action verb while keeping your exact original facts."
                else:
                    reason = "Tightens sentence clarity. If accurate, add a real measurable outcome from your work when editing."
                suggestions.append({
                    "id": f"sug-{uuid.uuid4().hex[:8]}",
                    "section": "experience",
                    "title": f"Refine Bullet — {role_title[:55]}",
                    "before_text": bullet.strip(),
                    "after_text": rewritten or bullet.strip(),
                    "reason": reason,
                    "status": "pending",
                    "edited_text": None,
                })

        # 4. Project Description Rewrites
        for proj in (project_items or fresh.get("projects") or [])[:3]:
            p_title = (proj.get("title") or "Project").strip()
            p_desc = (proj.get("description") or "").strip()
            p_techs = proj.get("technologies") or []
            if not p_desc:
                continue
            rewritten = _rewrite_bullet_truthfully(p_desc)
            if p_techs:
                missing_in_desc = [t for t in p_techs if t.lower() not in rewritten.lower()]
                if missing_in_desc:
                    rewritten = f"{rewritten.rstrip('.')} using {', '.join(missing_in_desc)}."
            suggestions.append({
                "id": f"sug-{uuid.uuid4().hex[:8]}",
                "section": "projects",
                "title": f"Polish Project — {p_title[:55]}",
                "before_text": p_desc,
                "after_text": rewritten,
                "reason": "Clarifies project contribution and surfaces actual technologies already detected in this project.",
                "status": "pending",
                "edited_text": None,
            })

        return {
            "target_role": effective_role,
            "weak_sections": weak_sections,
            "missing_keywords": missing_keywords,
            "suggestions": suggestions,
            "ai_source": "deterministic_assistant",
            "ats_score_current": fresh.get("ats_score", 0.0),
        }

    @classmethod
    def build_improved_pdf(
        cls,
        original_resume_data: Dict[str, Any],
        improvement_suggestions: List[Dict[str, Any]],
        target_role: Optional[str] = None,
    ) -> bytes:
        """
        Generates a clean, ATS-readable PDF 1.4 resume applying ONLY accepted suggestions
        (using edited_text if the candidate customized a suggestion). Original file stays untouched.
        """
        accepted_by_section: Dict[str, List[Dict[str, Any]]] = {}
        for sug in improvement_suggestions:
            if sug.get("status") == "accepted":
                sec = (sug.get("section") or "general").lower()
                accepted_by_section.setdefault(sec, []).append(sug)

        def _effective_text(sug: Dict[str, Any]) -> str:
            return (sug.get("edited_text") or sug.get("after_text") or "").strip()

        # Candidate header (real data only)
        name = original_resume_data.get("candidate_name") or "Candidate Resume"
        contact_parts = [
            p for p in [
                original_resume_data.get("email"),
                original_resume_data.get("phone"),
            ] if p
        ]
        role_line = target_role or original_resume_data.get("detected_role") or ""

        # Summary
        summary_text = original_resume_data.get("summary") or ""
        if accepted_by_section.get("summary"):
            summary_text = _effective_text(accepted_by_section["summary"][0])

        # Skills
        skills_obj = original_resume_data.get("skills") or {}
        skills_line = ", ".join(skills_obj.get("all_skills") or [])
        if accepted_by_section.get("skills"):
            skills_line = _effective_text(accepted_by_section["skills"][0])

        # Build wrapped document lines as (text, font_size, is_bold)
        doc_lines: List[tuple] = []

        def add_wrapped(text: str, size: int = 9, bold: bool = False, width: int = 92, indent: str = ""):
            if not (text or "").strip():
                return
            for part in textwrap.wrap(text.strip(), width=width) or [text.strip()]:
                doc_lines.append((indent + part, size, bold))

        add_wrapped(name.upper(), size=16, bold=True, width=60)
        if role_line:
            add_wrapped(role_line, size=10, bold=True, width=85)
        if contact_parts:
            add_wrapped(" | ".join(contact_parts), size=9, bold=False, width=95)
        doc_lines.append(("", 6, False))

        if summary_text:
            doc_lines.append(("PROFESSIONAL SUMMARY", 11, True))
            add_wrapped(summary_text, size=9, bold=False, width=94)
            doc_lines.append(("", 6, False))

        if skills_line:
            doc_lines.append(("TECHNICAL SKILLS", 11, True))
            add_wrapped(skills_line, size=9, bold=False, width=94)
            doc_lines.append(("", 6, False))

        # Experience (apply accepted bullet rewrites matching before_text)
        exp_rewrites = {
            (s.get("before_text") or "").strip(): _effective_text(s)
            for s in accepted_by_section.get("experience", [])
        }
        all_exp = (original_resume_data.get("work_experience") or []) + (original_resume_data.get("internships") or [])
        if all_exp:
            doc_lines.append(("EXPERIENCE & INTERNSHIPS", 11, True))
            for entry in all_exp:
                hdr = entry.get("title") or ""
                if entry.get("duration") and entry["duration"] not in hdr:
                    hdr = f"{hdr} ({entry['duration']})"
                add_wrapped(hdr, size=9, bold=True, width=92)
                for b in entry.get("details") or []:
                    final_b = exp_rewrites.get(b.strip(), b.strip())
                    add_wrapped(f"- {final_b}", size=9, bold=False, width=90, indent="  ")
            doc_lines.append(("", 6, False))

        # Projects (apply accepted project rewrites matching before_text)
        proj_rewrites = {
            (s.get("before_text") or "").strip(): _effective_text(s)
            for s in accepted_by_section.get("projects", [])
        }
        projects = original_resume_data.get("project_items") or []
        if projects:
            doc_lines.append(("PROJECTS", 11, True))
            for pr in projects:
                add_wrapped(pr.get("title") or "Project", size=9, bold=True, width=92)
                desc = (pr.get("description") or "").strip()
                if desc:
                    final_d = proj_rewrites.get(desc, desc)
                    add_wrapped(f"- {final_d}", size=9, bold=False, width=90, indent="  ")
            doc_lines.append(("", 6, False))

        # Education
        edu = original_resume_data.get("education_items") or []
        if edu:
            doc_lines.append(("EDUCATION", 11, True))
            for e in edu:
                add_wrapped(e.get("degree") or e.get("raw_line") or "", size=9, bold=False, width=92)
            doc_lines.append(("", 6, False))

        # Certifications
        certs = original_resume_data.get("certification_items") or []
        if certs:
            doc_lines.append(("CERTIFICATIONS", 11, True))
            add_wrapped(", ".join(certs), size=9, bold=False, width=94)

        # Paginate into valid PDF 1.4 pages
        pages: List[List[tuple]] = [[]]
        y = 750
        for item in doc_lines:
            line_h = 18 if item[1] >= 14 else (14 if item[1] >= 11 else (8 if item[0] == "" else 12))
            if y - line_h < 48:
                pages.append([])
                y = 750
            pages[-1].append((item[0], item[1], item[2], y))
            y -= line_h

        objects: List[bytes] = []
        kids_refs = " ".join(f"{5 + 2*i} 0 R" for i in range(len(pages)))
        objects.append(b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n")
        objects.append(f"2 0 obj\n<< /Type /Pages /Kids [{kids_refs}] /Count {len(pages)} >>\nendobj\n".encode("latin-1"))
        objects.append(b"3 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n")
        objects.append(b"4 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>\nendobj\n")

        for i, plines in enumerate(pages):
            pnum = 5 + 2 * i
            cnum = 6 + 2 * i
            ops = []
            for text_str, size, is_bold, yy in plines:
                if not text_str:
                    continue
                font_ref = "/F2" if is_bold else "/F1"
                ops.append(f"BT {font_ref} {size} Tf 48 {yy} Td ({_pdf_escape(text_str)}) Tj ET")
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
