import io
import os
import sys
import uuid

BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from fastapi.testclient import TestClient

from app.main import app
from app.database.database import SessionLocal, init_db
from app.models.resume import Resume
from app.services.file_service import FileService


def _pdf_escape(s: str) -> str:
    return s.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def build_resume_pdf(lines) -> bytes:
    """Build a valid multi-page PDF 1.4 document with zero external dependencies."""
    pages = [[]]
    for line in lines:
        if line == "__PAGEBREAK__":
            pages.append([])
        else:
            pages[-1].append(line)

    # Object numbering:
    # 1: Catalog, 2: Pages, 3: Font (Helvetica)
    # For each page i: page_obj = 4 + 2*i, content_obj = 5 + 2*i
    objects = []
    kids_refs = " ".join(f"{4 + 2*i} 0 R" for i in range(len(pages)))
    objects.append(b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n")
    objects.append(f"2 0 obj\n<< /Type /Pages /Kids [{kids_refs}] /Count {len(pages)} >>\nendobj\n".encode("latin-1"))
    objects.append(b"3 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n")

    for i, page_lines in enumerate(pages):
        page_num = 4 + 2 * i
        cont_num = 5 + 2 * i
        stream_parts = ["BT /F1 10 Tf 48 750 Td 14 TL"]
        for ln in page_lines:
            stream_parts.append(f"({_pdf_escape(ln)}) Tj T*")
        stream_parts.append("ET")
        stream_bytes = "\n".join(stream_parts).encode("latin-1", errors="replace")

        objects.append(
            f"{page_num} 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            f"/Resources << /Font << /F1 3 0 R >> >> /Contents {cont_num} 0 R >>\nendobj\n".encode("latin-1")
        )
        objects.append(
            f"{cont_num} 0 obj\n<< /Length {len(stream_bytes)} >>\nstream\n".encode("latin-1")
            + stream_bytes
            + b"\nendstream\nendobj\n"
        )

    out = bytearray(b"%PDF-1.4\n")
    offsets = [0]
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


def main():
    init_db()
    client = TestClient(app)
    db = SessionLocal()
    created_resume_ids = []
    passed = []
    failed = []

    def check(name: str, cond: bool, detail: str = ""):
        if cond:
            print(f"[PASS] {name}")
            passed.append(name)
        else:
            print(f"[FAIL] {name} -- {detail}")
            failed.append((name, detail))

    try:
        # 1. Verify /my-resume HTML serves 200 without fake Elena Vance hardcoded skills
        page_res = client.get("/my-resume")
        html = page_res.text
        check(
            "/my-resume serves 200 with live analysis containers",
            page_res.status_code == 200
            and 'id="resume-analysis-card"' in html
            and 'id="extracted-skills-body"' in html
            and 'id="resume-sections-card"' in html
            and 'id="resume-error-banner"' in html
            and "Elena_Vance_Staff_Engineer.pdf" not in html,
            f"status={page_res.status_code}",
        )

        # 2. Authenticate as Candidate
        login_res = client.post("/api/v1/auth/login", json={
            "email": "candidate@smarthire.ai",
            "password": "CandidatePass123!",
        })
        check("Candidate login succeeds", login_res.status_code == 200, login_res.text)
        headers = {"Authorization": f"Bearer {login_res.json()['access_token']}"}
        user_id = login_res.json()["user"]["id"]

        # 3. Create a rich 2-page PDF resume
        suffix = uuid.uuid4().hex[:6]
        filename = f"Priya_Verma_Resume_{suffix}.pdf"
        pdf_bytes = build_resume_pdf([
            "Priya Verma",
            "priya.verma@example.com | +91 9876543210 | linkedin.com/in/priyaverma | github.com/priyaverma",
            "Summary",
            "Full Stack Software Engineer with 4 years of experience building scalable cloud web platforms using Python, React, and PostgreSQL.",
            "Technical Skills",
            "Languages: Python, TypeScript, JavaScript, SQL",
            "Frameworks & Tools: FastAPI, React, Next.js, Node.js, Docker, Kubernetes, AWS, PostgreSQL, Redis, Git",
            "Concepts: Distributed Systems, Microservices, REST APIs, CI/CD, Machine Learning, Agile, Leadership, Communication, Teamwork",
            "Work Experience",
            "Software Engineer - CloudNova Tech (Jan 2022 - Present)",
            "- Reduced API latency by 42% using Redis caching and SQLAlchemy query tuning.",
            "- Built microservices with FastAPI, PostgreSQL, and Docker serving 200k monthly users.",
            "Internship Experience",
            "Backend Developer Intern - DataBridge Labs (May 2021 - Aug 2021)",
            "- Developed automated ETL pipelines in Python and improved data reliability by 25%.",
            "__PAGEBREAK__",
            "Projects",
            "SmartHire Analytics Platform",
            "- Engineered a real-time recruitment dashboard with React, TypeScript, FastAPI, and PostgreSQL.",
            "Education",
            "B.Tech in Computer Science, NIT Trichy, 2021",
            "Certifications",
            "AWS Certified Solutions Architect",
        ])

        # 4. Upload resume and verify complete analysis response
        up_res = client.post(
            "/api/v1/resumes/upload",
            headers=headers,
            files={"file": (filename, pdf_bytes, "application/pdf")},
            data={"is_primary": "true"},
        )
        check("POST /resumes/upload succeeds (201)", up_res.status_code == 201, up_res.text)
        data = up_res.json()
        rid = data["id"]
        created_resume_ids.append(rid)

        check("Upload status is 'parsed'", data["upload_status"] == "parsed", data["upload_status"])
        check("ATS score > 60 (real score, not 0)", data["ats_score"] > 60, f"ats={data['ats_score']}")
        check("Multi-page count extracted (2 pages)", data["page_count"] == 2, f"page_count={data['page_count']}")
        check("Candidate name extracted", data.get("candidate_name") == "Priya Verma", f"name={data.get('candidate_name')}")
        check("Email extracted", data.get("email") == "priya.verma@example.com", f"email={data.get('email')}")
        check("Phone extracted", bool(data.get("phone")) and "9876543210" in data.get("phone"), f"phone={data.get('phone')}")
        check("Professional summary extracted", bool(data.get("summary")), f"summary={data.get('summary')}")
        check("Programming languages extracted", "Python" in data["skills"]["programming_languages"] and "TypeScript" in data["skills"]["programming_languages"], str(data["skills"]["programming_languages"]))
        check("Frameworks & tools extracted", "FastAPI" in data["skills"]["frameworks_and_tools"] and "React" in data["skills"]["frameworks_and_tools"], str(data["skills"]["frameworks_and_tools"]))
        check("Soft skills extracted", "Leadership" in data["skills"]["soft_skills"], str(data["skills"]["soft_skills"]))
        check("Education extracted", len(data["education_items"]) >= 1, str(data["education_items"]))
        check("Work experience extracted", len(data["work_experience"]) >= 1, str(data["work_experience"]))
        check("Internship experience extracted", len(data["internships"]) >= 1, str(data["internships"]))
        check("Projects extracted", len(data["project_items"]) >= 1, str(data["project_items"]))
        check("Certifications extracted", len(data["certification_items"]) >= 1, str(data["certification_items"]))

        # 5. Verify persistence on GET /api/v1/resumes/my-resumes
        list_res = client.get("/api/v1/resumes/my-resumes", headers=headers)
        check("GET /resumes/my-resumes succeeds (200)", list_res.status_code == 200)
        persisted = [r for r in list_res.json() if r["id"] == rid]
        check(
            "Analysis persists across refresh",
            len(persisted) == 1
            and persisted[0]["ats_score"] == data["ats_score"]
            and persisted[0]["candidate_name"] == "Priya Verma",
            str(persisted),
        )

        # 6. Verify deduplication on same-filename re-upload
        up_res2 = client.post(
            "/api/v1/resumes/upload",
            headers=headers,
            files={"file": (filename, pdf_bytes, "application/pdf")},
            data={"is_primary": "true"},
        )
        same_name_rows = db.query(Resume).filter(Resume.user_id == user_id, Resume.original_filename == filename).all()
        check(
            "Re-uploading same filename updates existing record (no duplicate)",
            up_res2.status_code == 201 and up_res2.json()["id"] == rid and len(same_name_rows) == 1,
            f"count={len(same_name_rows)}",
        )

        # 7. Verify authenticated download endpoint works
        dl_res = client.get(f"/api/v1/resumes/download/{rid}", headers=headers)
        check("Authenticated download returns 200 PDF", dl_res.status_code == 200 and len(dl_res.content) > 500, f"status={dl_res.status_code}")

        # 8. Verify empty/unreadable PDF returns 422 error (not fake 0/100 success)
        blank_pdf = build_resume_pdf([])
        blank_res = client.post(
            "/api/v1/resumes/upload",
            headers=headers,
            files={"file": (f"empty_{suffix}.pdf", blank_pdf, "application/pdf")},
            data={"is_primary": "false"},
        )
        check(
            "Empty/scanned PDF rejected cleanly with 422",
            blank_res.status_code == 422 and "no readable digital text" in blank_res.text.lower(),
            f"status={blank_res.status_code} body={blank_res.text}",
        )

    finally:
        for rid in created_resume_ids:
            row = db.query(Resume).filter(Resume.id == rid).first()
            if row:
                FileService.delete_file(row.file_path)
                db.delete(row)
        db.commit()
        db.close()

    print(f"\nSUMMARY: {len(passed)} passed, {len(failed)} failed")
    if failed:
        sys.exit(1)


if __name__ == "__main__":
    main()
