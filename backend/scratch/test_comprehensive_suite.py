import io
import os
import sys
import uuid
import wave
import math
import struct
import shutil
import subprocess
from datetime import datetime, timezone, timedelta
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))
os.chdir(BACKEND_DIR)

from fastapi.testclient import TestClient
from app.main import app
from app.database.database import init_db, SessionLocal
from app.models.user import User
from app.models.resume import Resume
from app.models.interview import (
    InterviewSession,
    InterviewAnswer,
    InterviewTranscription,
    FillerWordAnalysis,
    VocalEmotionAnalysis,
    EyeContactAnalysis,
    InterviewEvaluation,
)
from app.models.notification import Notification
from app.services.filler_word_service import FillerWordDetectionService
from app.services.evaluation_engine import InterviewEvaluationEngine
import app.web_routes as web_routes


RESULTS = []


def record(name: str, fn):
    try:
        detail = fn()
        RESULTS.append((name, "PASS", detail or ""))
        print(f"[PASS] {name}" + (f" — {detail}" if detail else ""))
    except Exception as exc:
        RESULTS.append((name, "FAIL", str(exc)))
        print(f"[FAIL] {name} — {exc}")


def make_wav_bytes(amplitude: int = 8000, duration: float = 1.0, rate: int = 16000) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(rate)
        nframes = int(rate * duration)
        frames = bytearray()
        for i in range(nframes):
            val = int(amplitude * math.sin(2.0 * math.pi * 320.0 * i / rate))
            frames.extend(struct.pack("<h", max(-32768, min(32767, val))))
        wf.writeframes(bytes(frames))
    return buf.getvalue()


def make_minimal_pdf(text: str = "Python FastAPI PostgreSQL React Docker") -> bytes:
    stream = f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET".encode("latin-1")
    objs = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        f"<< /Length {len(stream)} >>\nstream\n".encode("ascii") + stream + b"\nendstream",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offs = [0]
    for idx, o in enumerate(objs, 1):
        offs.append(len(out))
        out.extend(f"{idx} 0 obj\n".encode("ascii") + o + b"\nendobj\n")
    xref = len(out)
    out.extend(f"xref\n0 {len(objs)+1}\n0000000000 65535 f \n".encode("ascii"))
    for off in offs[1:]:
        out.extend(f"{off:010d} 00000 n \n".encode("ascii"))
    out.extend(f"trailer\n<< /Size {len(objs)+1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode("ascii"))
    return bytes(out)


def run_suite():
    init_db()
    uid = uuid.uuid4().hex[:8]
    cand_a_email = f"qa_cand_a_{uid}@example.com"
    cand_b_email = f"qa_cand_b_{uid}@example.com"
    pw = "StrongTestPass123!"
    ctx = {}

    with TestClient(app) as client:
        # 1. Registration & Login
        def t1_auth():
            r1 = client.post("/api/v1/auth/register", json={
                "full_name": "QA Candidate A",
                "email": cand_a_email,
                "password": pw,
                "confirm_password": pw,
                "role": "candidate",
            })
            assert r1.status_code in (200, 201), r1.text
            ctx["cand_a_id"] = r1.json().get("user", {}).get("id") or r1.json().get("id")

            # Duplicate rejected
            dup = client.post("/api/v1/auth/register", json={
                "full_name": "QA Dup",
                "email": cand_a_email,
                "password": pw,
                "confirm_password": pw,
                "role": "candidate",
            })
            assert dup.status_code in (400, 409), f"Expected 400/409 for dup, got {dup.status_code}"

            # Register Candidate B for cross-user isolation checks
            r2 = client.post("/api/v1/auth/register", json={
                "full_name": "QA Candidate B",
                "email": cand_b_email,
                "password": pw,
                "confirm_password": pw,
                "role": "candidate",
            })
            assert r2.status_code in (200, 201), r2.text
            ctx["cand_b_id"] = r2.json().get("user", {}).get("id") or r2.json().get("id")

            # Wrong password rejected
            bad = client.post("/api/v1/auth/login", json={"email": cand_a_email, "password": "wrong"})
            assert bad.status_code == 401, f"Expected 401, got {bad.status_code}"

            # Valid logins
            la = client.post("/api/v1/auth/login", json={"email": cand_a_email, "password": pw})
            lb = client.post("/api/v1/auth/login", json={"email": cand_b_email, "password": pw})
            assert la.status_code == 200 and lb.status_code == 200
            ctx["ha"] = {"Authorization": f"Bearer {la.json()['access_token']}"}
            ctx["hb"] = {"Authorization": f"Bearer {lb.json()['access_token']}"}
            ctx["cand_a_id"] = la.json()["user"]["id"]
            ctx["cand_b_id"] = lb.json()["user"]["id"]
            return "register, dup check, bad pw, login A & B"

        record("1. User Registration & Login", t1_auth)

        # 2. JWT Authentication & Authorization
        def t2_jwt_rbac():
            assert client.get("/api/v1/users/me").status_code == 401
            assert client.get("/api/v1/users/me", headers={"Authorization": "Bearer bad.token.here"}).status_code == 401
            assert client.get("/api/v1/interviews/admin/stats", headers=ctx["ha"]).status_code == 403
            me = client.get("/api/v1/users/me", headers=ctx["ha"])
            assert me.status_code == 200 and me.json()["email"] == cand_a_email
            return "401 missing/bad JWT, 403 admin route RBAC, 200 /users/me"

        record("2. JWT Auth & RBAC Authorization", t2_jwt_rbac)

        # 3. Resume Upload & Parsing
        def t3_resume():
            bad_ext = client.post(
                "/api/v1/resumes/upload",
                headers=ctx["ha"],
                files={"file": ("malware.exe", b"MZ123", "application/octet-stream")},
            )
            assert bad_ext.status_code == 400, f"Expected 400, got {bad_ext.status_code}"

            # Empty/unreadable PDF rejected cleanly with 422
            bad_pdf = client.post(
                "/api/v1/resumes/upload",
                headers=ctx["ha"],
                files={"file": ("empty.pdf", make_minimal_pdf("Short"), "application/pdf")},
            )
            assert bad_pdf.status_code == 422, f"Expected 422 for unreadable PDF, got {bad_pdf.status_code}"

            # Genuine DOCX resume built with python-docx
            from docx import Document
            doc = Document()
            doc.add_heading("QA Candidate A — Senior Full Stack Engineer", level=1)
            doc.add_paragraph("Experience: 6 years building scalable APIs and web platforms.")
            doc.add_paragraph("Skills: Python, FastAPI, PostgreSQL, React, TypeScript, Docker, Redis, AWS.")
            doc.add_paragraph("Education: B.S. in Computer Science, Example University.")
            docx_buf = io.BytesIO()
            doc.save(docx_buf)
            docx_bytes = docx_buf.getvalue()

            up = client.post(
                "/api/v1/resumes/upload",
                headers=ctx["ha"],
                files={"file": ("qa_resume.docx", docx_bytes, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
            )
            assert up.status_code in (200, 201), f"Upload failed: {up.status_code} {up.text}"
            rid = up.json().get("id") or up.json().get("resume_id")
            ctx["resume_id"] = rid
            return f"DOCX uploaded & parsed (id={rid[:8]}), .exe 400, empty PDF 422"

        record("3. Resume Upload & Parsing", t3_resume)

        # 4. AI Interview Question Generation
        def t4_gen():
            invalid = client.post("/api/v1/interviews/generate", headers=ctx["ha"], json={
                "job_role": "X",
                "number_of_questions": 99,
            })
            assert invalid.status_code == 422, f"Expected 422, got {invalid.status_code}"

            gen = client.post("/api/v1/interviews/generate", headers=ctx["ha"], json={
                "job_role": "Full Stack Engineer",
                "required_skills": ["Python", "FastAPI", "PostgreSQL", "React"],
                "difficulty": "Medium",
                "interview_type": "mixed",
                "number_of_questions": 2,
                "duration_minutes": 20,
                "resume_id": ctx.get("resume_id"),
            })
            assert gen.status_code in (200, 201), gen.text
            data = gen.json()
            assert len(data["questions"]) == 2
            ctx["sid"] = data["session_id"]
            ctx["qs"] = data["questions"]
            return f"session={ctx['sid'][:8]}, 2 questions, invalid config 422"

        record("4. AI Interview Question Generation", t4_gen)

        # 5. Interview Session Management & Cross-User Isolation
        def t5_session():
            sid = ctx["sid"]
            assert client.get("/api/v1/interviews/sessions/nonexistent-id-xyz", headers=ctx["ha"]).status_code == 404
            assert client.get(f"/api/v1/interviews/sessions/{sid}", headers=ctx["hb"]).status_code == 403
            st = client.post(f"/api/v1/interviews/sessions/{sid}/start", headers=ctx["ha"])
            assert st.status_code == 200 and st.json()["status"] == "in_progress"
            active = client.get(f"/api/v1/interviews/sessions/{sid}", headers=ctx["ha"])
            assert active.status_code == 200 and len(active.json()["questions"]) == 2
            return "404 invalid ID, 403 cross-user, start -> in_progress"

        record("5. Interview Session Management", t5_session)

        # 6. Speech-to-Text Functionality
        def t6_stt():
            sid = ctx["sid"]
            q0 = ctx["qs"][0]
            assert client.get("/api/v1/interviews/stt/status").status_code == 200
            assert client.post(
                f"/api/v1/interviews/sessions/{sid}/transcribe",
                headers=ctx["ha"],
                files={"audio_file": ("empty.wav", b"", "audio/wav")},
                data={"question_text": q0["question_text"], "question_index": "0"},
            ).status_code == 400
            assert client.post(
                f"/api/v1/interviews/sessions/{sid}/transcribe",
                headers=ctx["ha"],
                files={"audio_file": ("bad.txt", b"abc", "text/plain")},
                data={"question_text": q0["question_text"], "question_index": "0"},
            ).status_code == 400
            sil = client.post(
                f"/api/v1/interviews/sessions/{sid}/transcribe",
                headers=ctx["ha"],
                files={"audio_file": ("silent.wav", make_wav_bytes(amplitude=0, duration=0.6), "audio/wav")},
                data={"question_text": q0["question_text"], "question_index": "0"},
            )
            assert sil.status_code == 200 and sil.json()["status"] == "empty"
            tx = client.post(
                f"/api/v1/interviews/sessions/{sid}/transcribe",
                headers=ctx["ha"],
                files={"audio_file": ("q1.wav", make_wav_bytes(amplitude=9000, duration=1.0), "audio/wav")},
                data={
                    "question_id": q0["id"],
                    "question_text": q0["question_text"],
                    "question_index": "0",
                    "duration_seconds": "22.0",
                    "client_transcript": "Um, in my previous role I built a FastAPI and PostgreSQL service, basically reducing latency by 45 percent.",
                },
            )
            assert tx.status_code == 200 and tx.json()["status"] == "completed"
            ctx["tx1_id"] = tx.json()["id"]
            assert client.get(f"/api/v1/interviews/sessions/{sid}/transcriptions", headers=ctx["hb"]).status_code == 403
            return f"STT status, empty/format/silence checks, tx saved ({ctx['tx1_id'][:8]})"

        record("6. Speech-to-Text Functionality", t6_stt)

        # 7. Filler-Word Detection (plus answer submission & dedup)
        def t7_fillers():
            sid = ctx["sid"]
            q0, q1 = ctx["qs"][0], ctx["qs"][1]
            # Submit Q1 twice (should upsert without duplicate)
            ans_payload = {
                "question_id": q0["id"],
                "question_text": q0["question_text"],
                "category": q0["category"],
                "transcript": "Um, so basically I designed a FastAPI service backed by PostgreSQL so that latency dropped by 45 percent. I like Python.",
                "duration_seconds": 25,
                "transcription_id": ctx.get("tx1_id"),
            }
            assert client.post(f"/api/v1/interviews/sessions/{sid}/submit-answer", headers=ctx["ha"], json=ans_payload).status_code == 200
            assert client.post(f"/api/v1/interviews/sessions/{sid}/submit-answer", headers=ctx["ha"], json=ans_payload).status_code == 200
            assert client.post(f"/api/v1/interviews/sessions/{sid}/submit-answer", headers=ctx["ha"], json={
                "question_id": q1["id"],
                "question_text": q1["question_text"],
                "category": q1["category"],
                "transcript": "Uh, like, on the React side I memoized components and wrote tests, you know, cutting re-renders by 30 percent.",
                "duration_seconds": 20,
            }).status_code == 200

            with SessionLocal() as db:
                cnt = db.query(InterviewAnswer).filter(InterviewAnswer.session_id == sid).count()
                assert cnt == 2, f"Expected 2 deduplicated answers, got {cnt}"

            fw = client.post(f"/api/v1/interviews/sessions/{sid}/filler-analysis", headers=ctx["ha"])
            assert fw.status_code == 200 and fw.json()["total_filler_words"] >= 5
            return f"dedup answers=2, fillers={fw.json()['total_filler_words']} ({fw.json()['filler_percentage']}%)"

        record("7. Filler-Word Detection & Deduplication", t7_fillers)

        # 8. Emotion / Vocal Characteristics Integration
        def t8_vocal():
            sid = ctx["sid"]
            tel = {"avg_rms": 0.12, "peak_rms": 0.25, "rms_std": 0.04, "zcr_mean": 0.07, "zcr_std": 0.02, "silence_ratio": 0.15, "duration_seconds": 20.0}
            assert client.post(f"/api/v1/interviews/sessions/{sid}/vocal-analysis", headers=ctx["ha"], json={"question_index": 0, "consent_granted": False, "telemetry": tel}).status_code == 403
            assert client.post(f"/api/v1/interviews/sessions/{sid}/vocal-analysis/consent", headers=ctx["ha"], json={"consent_granted": True}).status_code == 200
            v = client.post(f"/api/v1/interviews/sessions/{sid}/vocal-analysis", headers=ctx["ha"], json={"question_index": 0, "consent_granted": True, "telemetry": tel})
            assert v.status_code == 200 and v.json()["consent_granted"] is True
            assert client.get(f"/api/v1/interviews/sessions/{sid}/vocal-analysis", headers=ctx["hb"]).status_code == 403
            return f"consent 403 guard, opted-in conf_ind={v.json()['speaking_confidence_indicator']}"

        record("8. Vocal Emotion Analysis Integration", t8_vocal)

        # 9. Eye-Contact Tracking
        def t9_eye():
            sid = ctx["sid"]
            assert client.post(f"/api/v1/interviews/sessions/{sid}/eye-contact", headers=ctx["ha"], json={"consent_granted": False, "total_tracked_seconds": 20.0, "looking_at_camera_seconds": 15.0, "looking_away_seconds": 5.0}).status_code == 403
            e = client.post(f"/api/v1/interviews/sessions/{sid}/eye-contact", headers=ctx["ha"], json={
                "consent_granted": True, "total_tracked_seconds": 40.0,
                "looking_at_camera_seconds": 32.0, "looking_away_seconds": 8.0, "looking_away_count": 3,
            })
            assert e.status_code == 200 and e.json()["eye_contact_percentage"] == 80.0
            assert client.get(f"/api/v1/interviews/sessions/{sid}/eye-contact", headers=ctx["hb"]).status_code == 403
            return "consent 403 guard, numerical 80.0%, cross-user 403"

        record("9. Eye-Contact Tracking", t9_eye)

        # 10. AI Interview Scoring & Ethical Guardrail
        def t10_scoring():
            sid = ctx["sid"]
            comp = client.post(f"/api/v1/interviews/sessions/{sid}/complete", headers=ctx["ha"])
            assert comp.status_code == 200, comp.text
            # Post-completion answer rejected
            assert client.post(f"/api/v1/interviews/sessions/{sid}/submit-answer", headers=ctx["ha"], json={
                "question_text": "Late", "transcript": "Too late", "duration_seconds": 10,
            }).status_code == 400
            ev = client.get(f"/api/v1/interviews/sessions/{sid}/evaluation", headers=ctx["ha"])
            assert ev.status_code == 200 and ev.json()["overall_score"] > 0
            w = client.get("/api/v1/interviews/evaluation/weights").json()
            assert "eye_contact_percentage" in w["excluded_from_score"]
            return f"overall={ev.json()['overall_score']}, tier={ev.json()['performance_tier']}, post-complete 400"

        record("10. AI Interview Scoring & Evaluation", t10_scoring)

        # 11. Analytics Dashboard
        def t11_analytics():
            assert client.get("/api/v1/interviews/analytics/candidate").status_code == 401
            a = client.get("/api/v1/interviews/analytics/candidate?range_days=30", headers=ctx["ha"])
            assert a.status_code == 200 and a.json()["summary"]["total_completed"] == 1
            assert client.get("/api/v1/interviews/analytics/candidate?start_date=2099-01-01", headers=ctx["ha"]).json()["summary"]["total_sessions"] == 0
            assert client.get("/api/v1/interviews/analytics/candidate?start_date=bad", headers=ctx["ha"]).status_code == 400
            return "real stats=1 completed, date filter, invalid date 400"

        record("11. Analytics Dashboard API", t11_analytics)

        # 12. PDF Report Generation
        def t12_pdf():
            sid = ctx["sid"]
            reps = client.get("/api/v1/interviews/reports", headers=ctx["ha"])
            assert reps.status_code == 200 and len(reps.json()) == 1
            pdf = client.get(f"/api/v1/interviews/sessions/{sid}/report/pdf", headers=ctx["ha"])
            assert pdf.status_code == 200 and pdf.headers["content-type"].startswith("application/pdf")
            assert pdf.content.startswith(b"%PDF-1.4") and b"%%EOF" in pdf.content
            assert client.get(f"/api/v1/interviews/sessions/{sid}/report/pdf", headers=ctx["hb"]).status_code == 403
            return f"valid PDF ({len(pdf.content)} bytes), cross-user 403"

        record("12. PDF Report Generation", t12_pdf)

        # 13. Notifications
        def t13_notifications():
            na = client.get("/api/v1/notifications", headers=ctx["ha"]).json()
            assert na["unread_count"] >= 2
            nid = na["items"][0]["id"]
            assert client.patch(f"/api/v1/notifications/{nid}/read", headers=ctx["hb"]).status_code == 403
            assert client.patch(f"/api/v1/notifications/{nid}/read", headers=ctx["ha"]).status_code == 200
            assert client.post("/api/v1/notifications/mark-all-read", headers=ctx["ha"]).json()["unread_count"] == 0
            assert client.delete(f"/api/v1/notifications/{nid}", headers=ctx["ha"]).status_code == 200
            return f"auto-created={na['total']}, cross-user 403, mark read & delete"

        record("13. Notifications System", t13_notifications)

        # 14. Database Cascade Relationships & Cleanup
        def t14_db_cascade():
            sid = ctx["sid"]
            with SessionLocal() as db:
                s = db.query(InterviewSession).filter(InterviewSession.id == sid).first()
                assert s is not None
                db.delete(s)
                db.commit()
                for model in (InterviewAnswer, InterviewTranscription, FillerWordAnalysis, VocalEmotionAnalysis, EyeContactAnalysis, InterviewEvaluation):
                    left = db.query(model).filter(model.session_id == sid).count()
                    assert left == 0, f"Orphan rows left in {model.__tablename__}: {left}"
                # Clean QA users & resume
                for u_id in (ctx["cand_a_id"], ctx["cand_b_id"]):
                    db.query(Notification).filter(Notification.user_id == u_id).delete(synchronize_session=False)
                    db.query(Resume).filter(Resume.user_id == u_id).delete(synchronize_session=False)
                    db.query(User).filter(User.id == u_id).delete(synchronize_session=False)
                db.commit()
            audio_dir = BACKEND_DIR / "uploads" / "audio" / sid
            if audio_dir.exists():
                shutil.rmtree(audio_dir, ignore_errors=True)
            return "cascade delete verified across all 6 child tables"

        record("14. Database Relationships & Cascade Cleanup", t14_db_cascade)

        # 15. Frontend Routes, Responsive Meta & Embedded JS Syntax
        def t15_frontend():
            routes = [
                "/", "/login", "/register", "/candidate-dashboard", "/recruiter-dashboard",
                "/admin-dashboard", "/my-resume", "/user-profile", "/practice-library",
                "/live-mock-interview", "/candidate-assessment-report", "/analytics",
            ]
            for rt in routes:
                r = client.get(rt, headers={"Accept": "text/html"})
                assert r.status_code == 200, f"{rt} returned {r.status_code}"
                if "viewport" not in r.text.lower():
                    raise AssertionError(f"{rt} missing responsive viewport meta")

            script_names = [
                "DASHBOARD_SCRIPT", "LOGIN_SCRIPT", "REGISTER_SCRIPT",
                "LIVE_INTERVIEW_SCRIPT", "ASSESSMENT_REPORT_SCRIPT", "CANDIDATE_ANALYTICS_SCRIPT",
            ]
            checked = 0
            for sname in script_names:
                raw = getattr(web_routes, sname, None)
                if not raw:
                    continue
                js = raw.split("<script>", 1)[1] if "<script>" in raw else raw
                js = js.rsplit("</script>", 1)[0] if "</script>" in js else js
                tmp = BACKEND_DIR / "scratch" / f"_qa_{sname}.js"
                tmp.write_text(js, encoding="utf-8")
                try:
                    res = subprocess.run(["node", "--check", str(tmp)], capture_output=True, text=True)
                    assert res.returncode == 0, f"JS syntax error in {sname}: {res.stderr}"
                    checked += 1
                finally:
                    if tmp.exists():
                        tmp.unlink()
            return f"{len(routes)} HTML routes HTTP 200 + viewport, {checked} JS bundles syntax OK"

        record("15. Frontend-Backend Integration & JS Validation", t15_frontend)

    passed = sum(1 for _, st, _ in RESULTS if st == "PASS")
    failed = sum(1 for _, st, _ in RESULTS if st == "FAIL")
    print(f"\nSUMMARY: {passed} PASSED, {failed} FAILED out of {len(RESULTS)} tests.")
    if failed > 0:
        sys.exit(1)


if __name__ == "__main__":
    run_suite()
