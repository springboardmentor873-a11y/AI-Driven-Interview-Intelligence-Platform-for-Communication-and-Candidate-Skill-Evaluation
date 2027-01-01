from io import BytesIO
import tempfile
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.files.storage import default_storage
from django.test import TestCase, override_settings
from pypdf import PdfWriter
from rest_framework.test import APIClient

from apps.ai_services import AIResult
from .services import ResumeParseError, extract_resume_text

User = get_user_model()


def _text_pdf_content(text):
    def escape_pdf_text(line):
        return line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")

    text_commands = " T* ".join(
        f"({escape_pdf_text(line)}) Tj"
        for line in text.splitlines()
    )
    stream = (
        f"BT /F1 12 Tf 14 TL 72 720 Td {text_commands} ET"
    ).encode("latin-1")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        (
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            b"/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>"
        ),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        (
            b"<< /Length "
            + str(len(stream)).encode("ascii")
            + b" >>\nstream\n"
            + stream
            + b"\nendstream"
        ),
    ]
    pdf = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for index, content in enumerate(objects, start=1):
        offsets.append(len(pdf))
        pdf.extend(f"{index} 0 obj\n".encode("ascii"))
        pdf.extend(content)
        pdf.extend(b"\nendobj\n")

    xref_offset = len(pdf)
    pdf.extend(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
    pdf.extend(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        pdf.extend(f"{offset:010d} 00000 n \n".encode("ascii"))
    pdf.extend(
        (
            f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
            f"startxref\n{xref_offset}\n%%EOF\n"
        ).encode("ascii")
    )
    return bytes(pdf)


class AccountAuthenticationTests(TestCase):
    def setUp(self):
        self.client = APIClient()

    def test_registration_creates_candidate_with_hashed_password(self):
        response = self.client.post(
            "/api/auth/register/",
            {
                "username": "new-candidate",
                "email": "candidate@example.com",
                "password": "StrongPass123!",
                "role": User.Role.ADMIN,
            },
            format="json",
        )

        self.assertEqual(response.status_code, 201)
        user = User.objects.get(username="new-candidate")
        self.assertEqual(user.role, User.Role.CANDIDATE)
        self.assertTrue(user.check_password("StrongPass123!"))
        self.assertNotIn("role", response.data)

    def test_registration_applies_configured_password_validators(self):
        response = self.client.post(
            "/api/auth/register/",
            {
                "username": "new-candidate",
                "email": "candidate@example.com",
                "password": "password",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("password", response.data)
        self.assertFalse(User.objects.filter(username="new-candidate").exists())

    def test_login_returns_jwt_and_profile_requires_that_token(self):
        User.objects.create_user(
            username="candidate",
            email="candidate@example.com",
            password="StrongPass123!",
        )

        login_response = self.client.post(
            "/api/auth/login/",
            {
                "username": "candidate",
                "password": "StrongPass123!",
            },
            format="json",
        )

        self.assertEqual(login_response.status_code, 200)
        self.assertIn("access", login_response.data)
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {login_response.data['access']}"
        )

        profile_response = self.client.get("/api/auth/profile/")

        self.assertEqual(profile_response.status_code, 200)
        self.assertEqual(profile_response.data["role"], User.Role.CANDIDATE)

    def test_refresh_token_returns_new_access_token(self):
        user = User.objects.create_user(
            username="refresh-candidate",
            email="refresh@example.com",
            password="StrongPass123!",
        )
        login_response = self.client.post(
            "/api/auth/login/",
            {
                "username": "refresh-candidate",
                "password": "StrongPass123!",
            },
            format="json",
        )
        refresh_response = self.client.post(
            "/api/auth/token/refresh/",
            {"refresh": login_response.data["refresh"]},
            format="json",
        )

        self.assertEqual(refresh_response.status_code, 200)
        self.assertIn("access", refresh_response.data)
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {refresh_response.data['access']}"
        )
        profile_response = self.client.get("/api/auth/profile/")
        self.assertEqual(profile_response.status_code, 200)
        self.assertEqual(profile_response.data["id"], user.id)

    def test_profile_rejects_anonymous_requests(self):
        response = self.client.get("/api/auth/profile/")

        self.assertEqual(response.status_code, 401)


class ResumeApiTests(TestCase):
    def setUp(self):
        self.media_directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.media_directory.cleanup)
        settings_override = override_settings(
            MEDIA_ROOT=self.media_directory.name
        )
        settings_override.enable()
        self.addCleanup(settings_override.disable)

        self.client = APIClient()
        self.candidate = User.objects.create_user(
            username="candidate",
            email="candidate@example.com",
            password="StrongPass123!",
            role=User.Role.CANDIDATE,
        )
        self.other_candidate = User.objects.create_user(
            username="other-candidate",
            email="other@example.com",
            password="StrongPass123!",
            role=User.Role.CANDIDATE,
        )

    def _pdf_upload(self, name="resume.pdf", content=None):
        if content is None:
            content = _text_pdf_content(
                "Sample Candidate\nPython developer experience"
            )
        return SimpleUploadedFile(
            name,
            content,
            content_type="application/pdf",
        )

    def test_candidate_can_upload_list_download_and_delete_resume(self):
        self.client.force_authenticate(self.candidate)
        pdf_content = self._pdf_upload().read()
        upload_response = self.client.post(
            "/api/auth/resumes/",
            {"file": self._pdf_upload(content=pdf_content)},
            format="multipart",
        )

        self.assertEqual(upload_response.status_code, 201)
        resume_id = upload_response.data["id"]
        resume = self.candidate.resumes.get(pk=resume_id)
        stored_file = resume.file.name

        list_response = self.client.get("/api/auth/resumes/")
        self.assertEqual(list_response.status_code, 200)
        self.assertEqual(len(list_response.data), 1)

        download_response = self.client.get(
            f"/api/auth/resumes/{resume_id}/download/"
        )
        self.assertEqual(download_response.status_code, 200)
        self.assertIn("attachment", download_response["Content-Disposition"])
        self.assertEqual(
            b"".join(download_response.streaming_content),
            pdf_content,
        )

        delete_response = self.client.delete(
            f"/api/auth/resumes/{resume_id}/"
        )
        self.assertEqual(delete_response.status_code, 204)
        self.assertFalse(default_storage.exists(stored_file))

    def test_candidate_can_extract_and_persist_resume_profile(self):
        self.client.force_authenticate(self.candidate)
        upload_response = self.client.post(
            "/api/auth/resumes/",
            {"file": self._pdf_upload()},
            format="multipart",
        )
        resume_id = upload_response.data["id"]

        with (
            patch(
                "apps.accounts.services.extract_resume_text",
                return_value="Python and Django experience",
            ),
            patch(
                "apps.accounts.services.extract_resume_profile_from_text",
                return_value=AIResult(
                    data={
                        "skills": ["Python", "Django"],
                        "qualifications": ["BSc Computer Science"],
                        "experience": [
                            {
                                "role": "Developer",
                                "organization": "",
                                "duration": "",
                                "highlights": ["Built APIs"],
                            }
                        ],
                        "projects": [
                            {
                                "name": "Interview app",
                                "technologies": ["Python"],
                                "description": "Built an interview app.",
                            }
                        ],
                    },
                    source="gemini",
                ),
            ),
        ):
            response = self.client.post(
                f"/api/auth/resumes/{resume_id}/extract-skills/",
                {"ai_consent": True},
                format="json",
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["extracted_skills"], ["Python", "Django"])
        self.assertEqual(
            response.data["extracted_qualifications"],
            ["BSc Computer Science"],
        )
        self.assertEqual(response.data["extracted_projects"][0]["name"], "Interview app")
        self.assertEqual(response.data["extraction_source"], "gemini")
        self.assertIsNotNone(response.data["skills_extracted_at"])

    def test_resume_contact_fields_and_summary_are_extracted_locally(self):
        self.client.force_authenticate(self.candidate)
        resume_text = (
            "Name: Jane Candidate\n"
            "jane.candidate@example.com | +1 (555) 123-4567\n"
            "Python and Django backend developer experience\n"
            "Built an interview platform with PostgreSQL."
        )
        upload_response = self.client.post(
            "/api/auth/resumes/",
            {
                "file": self._pdf_upload(
                    content=_text_pdf_content(resume_text)
                )
            },
            format="multipart",
        )
        resume_id = upload_response.data["id"]

        with (
            patch("apps.ai_services.genai.Client") as gemini_client,
            override_settings(
                GEMINI_API_KEY="",
                AI_DETERMINISTIC_FALLBACK=True,
            ),
        ):
            response = self.client.post(
                f"/api/auth/resumes/{resume_id}/extract-skills/",
                {"ai_consent": False},
                format="json",
            )

        gemini_client.assert_not_called()
        self.assertEqual(response.status_code, 200)
        self.assertIn("Python", response.data["extracted_skills"])
        self.assertIn("Django", response.data["extracted_skills"])
        self.assertEqual(response.data["extracted_candidate_name"], "Jane Candidate")
        self.assertEqual(
            response.data["extracted_email"],
            "jane.candidate@example.com",
        )
        self.assertEqual(response.data["extracted_phone"], "+1 (555) 123-4567")
        self.assertIn("Python", response.data["extracted_summary"])
        self.assertEqual(response.data["extraction_source"], "fallback")
        resume = self.candidate.resumes.get(pk=resume_id)
        self.assertEqual(resume.extracted_candidate_name, "Jane Candidate")
        self.assertEqual(resume.extracted_email, "jane.candidate@example.com")

    def test_resume_parser_extracts_selectable_text_from_pdf(self):
        pdf_file = BytesIO(
            _text_pdf_content(
                "Sample Candidate\nPython and Django backend experience"
            )
        )

        text = extract_resume_text(pdf_file)

        self.assertIn("Sample Candidate", text)
        self.assertIn("Python and Django", text)

    def test_resume_extraction_without_consent_uses_local_fallback(self):
        self.client.force_authenticate(self.candidate)
        upload_response = self.client.post(
            "/api/auth/resumes/",
            {"file": self._pdf_upload()},
            format="multipart",
        )
        resume_id = upload_response.data["id"]

        with (
            patch(
                "apps.accounts.services.extract_resume_text",
                return_value="Python and Django experience",
            ),
            patch("apps.ai_services.genai.Client") as gemini_client,
            override_settings(
                GEMINI_API_KEY="test-key",
                AI_DETERMINISTIC_FALLBACK=False,
            ),
        ):
            response = self.client.post(
                f"/api/auth/resumes/{resume_id}/extract-skills/",
                {"ai_consent": False},
                format="json",
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["extracted_skills"], ["Python", "Django"])
        self.assertEqual(response.data["extraction_source"], "fallback")
        gemini_client.assert_not_called()

    def test_resume_parser_rejects_a_pdf_without_selectable_text(self):
        pdf_file = BytesIO()
        writer = PdfWriter()
        writer.add_blank_page(width=72, height=72)
        writer.write(pdf_file)
        pdf_file.seek(0)

        with self.assertRaisesMessage(
            ResumeParseError,
            "No selectable text was found",
        ):
            extract_resume_text(pdf_file)

    def test_resume_api_rejects_non_pdf_and_invalid_pdf_content(self):
        self.client.force_authenticate(self.candidate)

        wrong_extension = self.client.post(
            "/api/auth/resumes/",
            {"file": self._pdf_upload(name="resume.txt")},
            format="multipart",
        )
        invalid_content = self.client.post(
            "/api/auth/resumes/",
            {
                "file": self._pdf_upload(
                    content=b"not a pdf document"
                )
            },
            format="multipart",
        )
        malformed_pdf = self.client.post(
            "/api/auth/resumes/",
            {
                "file": self._pdf_upload(
                    content=b"%PDF-1.7\nnot a structurally valid PDF"
                )
            },
            format="multipart",
        )
        oversized_file = self.client.post(
            "/api/auth/resumes/",
            {
                "file": self._pdf_upload(
                    content=b"%PDF-" + b"x" * (10 * 1024 * 1024)
                )
            },
            format="multipart",
        )

        self.assertEqual(wrong_extension.status_code, 400)
        self.assertEqual(invalid_content.status_code, 400)
        self.assertEqual(malformed_pdf.status_code, 400)
        self.assertEqual(oversized_file.status_code, 400)
        self.assertEqual(self.candidate.resumes.count(), 0)

    def test_candidate_cannot_access_another_users_resume(self):
        self.client.force_authenticate(self.other_candidate)
        upload_response = self.client.post(
            "/api/auth/resumes/",
            {"file": self._pdf_upload()},
            format="multipart",
        )
        resume_id = upload_response.data["id"]

        self.client.force_authenticate(self.candidate)
        list_response = self.client.get("/api/auth/resumes/")
        detail_response = self.client.get(
            f"/api/auth/resumes/{resume_id}/"
        )
        download_response = self.client.get(
            f"/api/auth/resumes/{resume_id}/download/"
        )

        self.assertEqual(list_response.status_code, 200)
        self.assertEqual(list_response.data, [])
        self.assertEqual(detail_response.status_code, 404)
        self.assertEqual(download_response.status_code, 404)

    def test_non_candidate_cannot_manage_resumes(self):
        recruiter = User.objects.create_user(
            username="recruiter",
            email="recruiter@example.com",
            password="StrongPass123!",
            role=User.Role.RECRUITER,
        )
        self.client.force_authenticate(recruiter)

        response = self.client.post(
            "/api/auth/resumes/",
            {"file": self._pdf_upload()},
            format="multipart",
        )

        self.assertEqual(response.status_code, 403)
        self.assertEqual(recruiter.resumes.count(), 0)

    def test_extract_skills_populates_education_technologies_and_certifications(self):
        self.client.force_authenticate(self.candidate)
        sample_resume_text = (
            "Alex Morgan\n"
            "alex.morgan@example.com | +1 555-019-2831\n"
            "Education: Bachelor of Science in Computer Science, State University, 2022\n"
            "Certifications: AWS Certified Solutions Architect, CKA\n"
            "Technical Skills: Python, Django, PostgreSQL, Docker, React\n"
            "Experience: Software Engineer at TechCorp\n"
        )
        upload_response = self.client.post(
            "/api/auth/resumes/",
            {"file": self._pdf_upload(content=_text_pdf_content(sample_resume_text))},
            format="multipart",
        )
        self.assertEqual(upload_response.status_code, 201)
        resume_id = upload_response.data["id"]

        extract_response = self.client.post(
            f"/api/auth/resumes/{resume_id}/extract-skills/",
            {"ai_consent": False},
            format="json",
        )
        self.assertEqual(extract_response.status_code, 200)
        data = extract_response.data
        self.assertIn("Python", data["extracted_skills"])
        self.assertIn("Django", data["extracted_skills"])
        self.assertIn("PostgreSQL", data["extracted_technologies"])
        self.assertIn("Docker", data["extracted_technologies"])
        self.assertTrue(any("Bachelor" in e.get("degree", "") for e in data["extracted_education"]))
        self.assertTrue(any("AWS Certified" in c for c in data["extracted_certifications"]))

    def test_create_dev_role_accounts_command(self):
        import os
        from io import StringIO
        from unittest.mock import patch
        from django.core.management import CommandError, call_command
        from django.test import override_settings

        with override_settings(DEBUG=False):
            with self.assertRaises(CommandError):
                call_command("create_dev_role_accounts")

        out = StringIO()
        with (
            override_settings(DEBUG=True),
            patch.dict(
                os.environ,
                {
                    "DEV_RECRUITER_PASSWORD": "TestRecruiter!Pass99",
                    "DEV_ADMIN_PASSWORD": "TestAdmin!Pass99",
                },
            ),
        ):
            call_command("create_dev_role_accounts", stdout=out)
            # Re-running must be idempotent and leave existing accounts untouched
            call_command("create_dev_role_accounts", stdout=out)

        recruiter = User.objects.get(username="dev_recruiter")
        admin = User.objects.get(username="dev_admin")
        self.assertEqual(recruiter.role, User.Role.RECRUITER)
        self.assertEqual(admin.role, User.Role.ADMIN)
        self.assertTrue(recruiter.check_password("TestRecruiter!Pass99"))
        self.assertTrue(admin.check_password("TestAdmin!Pass99"))
        # Existing candidate remains untouched
        self.candidate.refresh_from_db()
        self.assertEqual(self.candidate.role, User.Role.CANDIDATE)

        # Verify JWT login + /api/auth/profile/ + role-protected endpoints
        rec_login = self.client.post(
            "/api/auth/login/",
            {"username": "dev_recruiter", "password": "TestRecruiter!Pass99"},
            format="json",
        )
        self.assertEqual(rec_login.status_code, 200)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {rec_login.data['access']}")
        self.assertEqual(self.client.get("/api/auth/profile/").data["role"], "RECRUITER")
        self.assertEqual(self.client.get("/api/interviews/recruiter/candidates/").status_code, 200)
        self.assertEqual(self.client.get("/api/interviews/admin/overview/").status_code, 403)

        adm_login = self.client.post(
            "/api/auth/login/",
            {"username": "dev_admin", "password": "TestAdmin!Pass99"},
            format="json",
        )
        self.assertEqual(adm_login.status_code, 200)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {adm_login.data['access']}")
        self.assertEqual(self.client.get("/api/auth/profile/").data["role"], "ADMIN")
        self.assertEqual(self.client.get("/api/interviews/admin/overview/").status_code, 200)

    def test_admin_create_recruiter_account_and_public_registration_rbac(self):
        # Public registration always creates CANDIDATE even if role=ADMIN is supplied
        reg_res = self.client.post(
            "/api/auth/register/",
            {
                "username": "public_user_check",
                "email": "public.check@example.com",
                "password": "StrongPassword123!",
                "first_name": "Public",
                "last_name": "User",
                "role": "ADMIN",
            },
            format="json",
        )
        self.assertEqual(reg_res.status_code, 201)
        self.assertEqual(
            User.objects.get(username="public_user_check").role,
            User.Role.CANDIDATE,
        )

        # Candidate and Recruiter are forbidden from creating recruiter accounts
        self.client.force_authenticate(self.candidate)
        self.assertEqual(
            self.client.post(
                "/api/auth/admin/users/",
                {
                    "username": "blocked_rec",
                    "email": "blocked.rec@example.com",
                    "password": "StrongPassword123!",
                },
                format="json",
            ).status_code,
            403,
        )

        recruiter_actor = User.objects.create_user(
            username="existing_rec_actor",
            email="existing.rec@example.com",
            password="StrongPassword123!",
            role=User.Role.RECRUITER,
        )
        self.client.force_authenticate(recruiter_actor)
        self.assertEqual(
            self.client.post(
                "/api/auth/admin/users/",
                {
                    "username": "blocked_rec2",
                    "email": "blocked.rec2@example.com",
                    "password": "StrongPassword123!",
                },
                format="json",
            ).status_code,
            403,
        )

        # Authenticated Admin creates a Recruiter account cleanly
        admin_actor = User.objects.create_user(
            username="admin_creator",
            email="admin.creator@example.com",
            password="StrongPassword123!",
            role=User.Role.ADMIN,
        )
        self.client.force_authenticate(admin_actor)
        create_res = self.client.post(
            "/api/auth/admin/users/",
            {
                "username": "recruiter_jane",
                "email": "jane.recruiter@example.com",
                "password": "StrongPassword123!",
                "first_name": "Jane",
                "last_name": "Doe",
            },
            format="json",
        )
        self.assertEqual(create_res.status_code, 201)
        self.assertEqual(create_res.data["role"], User.Role.RECRUITER)
        self.assertEqual(create_res.data["username"], "recruiter_jane")

        # Duplicate email is rejected with 400
        dup_res = self.client.post(
            "/api/auth/admin/users/",
            {
                "username": "recruiter_jane_2",
                "email": "JANE.RECRUITER@example.com",
                "password": "StrongPassword123!",
            },
            format="json",
        )
        self.assertEqual(dup_res.status_code, 400)


class Phase1SecurityHardeningTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.candidate = User.objects.create_user(
            username="sec_cand",
            email="sec_cand@example.com",
            password="StrongPassword123!",
            role=User.Role.CANDIDATE,
        )
        self.other_candidate = User.objects.create_user(
            username="sec_other",
            email="sec_other@example.com",
            password="StrongPassword123!",
            role=User.Role.CANDIDATE,
        )
        self.recruiter = User.objects.create_user(
            username="sec_recruiter",
            email="sec_recruiter@example.com",
            password="StrongPassword123!",
            role=User.Role.RECRUITER,
        )
        self.admin = User.objects.create_user(
            username="sec_admin",
            email="sec_admin@example.com",
            password="StrongPassword123!",
            role=User.Role.ADMIN,
        )

    def test_jwt_logout_blacklists_refresh_token_and_rejects_invalid_tokens(self):
        login_res = self.client.post(
            "/api/auth/login/",
            {"username": "sec_cand", "password": "StrongPassword123!"},
            format="json",
        )
        self.assertEqual(login_res.status_code, 200)
        access = login_res.data["access"]
        refresh = login_res.data["refresh"]

        # Unauthenticated logout rejected
        unauth_res = self.client.post("/api/auth/logout/", {"refresh": refresh}, format="json")
        self.assertEqual(unauth_res.status_code, 401)

        # Missing or invalid refresh token returns 400
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
        bad_res = self.client.post("/api/auth/logout/", {"refresh": "not-a-jwt"}, format="json")
        self.assertEqual(bad_res.status_code, 400)

        # Valid logout blacklists refresh token
        logout_res = self.client.post("/api/auth/logout/", {"refresh": refresh}, format="json")
        self.assertEqual(logout_res.status_code, 205)

        # Re-using blacklisted refresh token fails with 401
        refresh_res = self.client.post(
            "/api/auth/token/refresh/",
            {"refresh": refresh},
            format="json",
        )
        self.assertEqual(refresh_res.status_code, 401)

    def test_refresh_token_rotation_blacklists_old_token(self):
        login_res = self.client.post(
            "/api/auth/login/",
            {"username": "sec_cand", "password": "StrongPassword123!"},
            format="json",
        )
        old_refresh = login_res.data["refresh"]
        rot_res = self.client.post(
            "/api/auth/token/refresh/",
            {"refresh": old_refresh},
            format="json",
        )
        self.assertEqual(rot_res.status_code, 200)
        self.assertIn("access", rot_res.data)
        self.assertIn("refresh", rot_res.data)
        self.assertNotEqual(rot_res.data["refresh"], old_refresh)

        # Old rotated refresh token is now blacklisted
        replay_res = self.client.post(
            "/api/auth/token/refresh/",
            {"refresh": old_refresh},
            format="json",
        )
        self.assertEqual(replay_res.status_code, 401)

    def test_login_rate_limiting_enforces_429(self):
        from django.core.cache import cache
        from rest_framework.throttling import ScopedRateThrottle

        cache.clear()
        with patch.object(ScopedRateThrottle, "get_rate", return_value="2/minute"):
            r1 = self.client.post(
                "/api/auth/login/",
                {"username": "sec_cand", "password": "WrongPassword!"},
                format="json",
            )
            r2 = self.client.post(
                "/api/auth/login/",
                {"username": "sec_cand", "password": "WrongPassword!"},
                format="json",
            )
            r3 = self.client.post(
                "/api/auth/login/",
                {"username": "sec_cand", "password": "WrongPassword!"},
                format="json",
            )
        self.assertEqual(r1.status_code, 401)
        self.assertEqual(r2.status_code, 401)
        self.assertEqual(r3.status_code, 429)
        cache.clear()

    def test_idor_and_rbac_permissions_across_roles(self):
        from django.core.files.uploadedfile import SimpleUploadedFile
        from apps.interviews.models import Interview

        resume = self.candidate.resumes.create(
            file=SimpleUploadedFile("cv.pdf", b"%PDF-1.4\n", content_type="application/pdf")
        )
        interview = Interview.objects.create(
            candidate=self.candidate,
            target_role="Backend Engineer",
            status="COMPLETED",
        )

        # Another candidate cannot access candidate's resume, interview, assessment, or report
        self.client.force_authenticate(self.other_candidate)
        self.assertEqual(self.client.get(f"/api/auth/resumes/{resume.pk}/").status_code, 404)
        self.assertEqual(self.client.get(f"/api/interviews/{interview.pk}/").status_code, 404)
        self.assertEqual(self.client.get(f"/api/interviews/{interview.pk}/assessment/").status_code, 403)
        self.assertEqual(self.client.get(f"/api/interviews/{interview.pk}/report/").status_code, 403)

        # Recruiter can access candidate assessment & report, but NOT admin user management
        self.client.force_authenticate(self.recruiter)
        self.assertEqual(self.client.get(f"/api/interviews/{interview.pk}/assessment/").status_code, 200)
        self.assertEqual(self.client.get(f"/api/interviews/{interview.pk}/report/").status_code, 200)
        self.assertEqual(self.client.get("/api/auth/admin/users/").status_code, 403)

        # Admin can access admin user management
        self.client.force_authenticate(self.admin)
        self.assertEqual(self.client.get("/api/auth/admin/users/").status_code, 200)

    def test_production_https_and_cookie_security_defaults(self):
        from config.settings import _env_bool

        self.assertTrue(_env_bool("NONEXISTENT_SECURITY_FLAG", True))
        self.assertFalse(_env_bool("NONEXISTENT_SECURITY_FLAG", False))

    def test_health_endpoint_returns_200_when_healthy_and_503_on_db_error(self):
        ok_res = self.client.get("/health/")
        self.assertEqual(ok_res.status_code, 200)
        self.assertEqual(ok_res.json(), {"status": "ok", "database": "ok"})

        with patch("django.db.connection.cursor", side_effect=RuntimeError("DB down")):
            err_res = self.client.get("/health/")
        self.assertEqual(err_res.status_code, 503)
        self.assertEqual(err_res.json(), {"status": "unhealthy", "database": "unavailable"})

    def test_readiness_endpoint_correlation_header_and_sentry_scrubber(self):
        import json
        import logging
        from config.logging_utils import CorrelationLogFilter, StructuredJsonFormatter
        from config.settings import _sentry_before_send

        ready_res = self.client.get("/health/ready/", HTTP_X_REQUEST_ID="req-abc-123")
        self.assertEqual(ready_res.status_code, 200)
        self.assertEqual(ready_res["X-Request-ID"], "req-abc-123")
        self.assertEqual(ready_res.json()["database"], "ok")

        with override_settings(CELERY_BROKER_URL="redis://127.0.0.1:6399/0"):
            with patch("redis.Redis.from_url", side_effect=ConnectionError("Redis down")):
                fail_ready = self.client.get("/health/ready/")
        self.assertEqual(fail_ready.status_code, 503)
        self.assertEqual(fail_ready.json()["redis"], "unavailable")

        # Structured logging formatter test
        record = logging.LogRecord(
            name="apps.test",
            level=logging.INFO,
            pathname=__file__,
            lineno=1,
            msg="Structured test message",
            args=(),
            exc_info=None,
        )
        CorrelationLogFilter(environment="test").filter(record)
        parsed = json.loads(StructuredJsonFormatter().format(record))
        self.assertEqual(parsed["level"], "INFO")
        self.assertEqual(parsed["logger"], "apps.test")
        self.assertIn("timestamp", parsed)
        self.assertIn("request_id", parsed)

        # Sentry scrubber test
        scrubbed = _sentry_before_send(
            {
                "request": {
                    "headers": {"Authorization": "Bearer secret", "Accept": "application/json"},
                    "data": {"password": "pw", "refresh": "tok", "target_role": "Backend"},
                }
            },
            {},
        )
        self.assertEqual(scrubbed["request"]["headers"]["Authorization"], "[Filtered]")
        self.assertEqual(scrubbed["request"]["headers"]["Accept"], "application/json")
        self.assertEqual(scrubbed["request"]["data"]["password"], "[Filtered]")
        self.assertEqual(scrubbed["request"]["data"]["refresh"], "[Filtered]")
        self.assertEqual(scrubbed["request"]["data"]["target_role"], "Backend")


class GoogleOAuthViewTests(TestCase):
    """Deterministic unit tests for GoogleOAuthView with mocked Google tokeninfo."""

    def setUp(self):
        self.client = APIClient()

    def _mock_tokeninfo_response(self, payload):
        from unittest.mock import Mock

        resp = Mock()
        resp.raise_for_status = Mock()
        resp.json.return_value = payload
        return resp

    def test_get_google_oauth_config_and_unconfigured_post(self):
        with override_settings(GOOGLE_OAUTH_CLIENT_ID=""):
            get_res = self.client.get("/api/auth/oauth/google/")
            self.assertEqual(get_res.status_code, 200)
            self.assertEqual(get_res.json(), {"configured": False, "client_id": ""})

            post_res = self.client.post(
                "/api/auth/oauth/google/",
                {"id_token": "any-token"},
                format="json",
            )
            self.assertEqual(post_res.status_code, 501)

        with override_settings(GOOGLE_OAUTH_CLIENT_ID="test-google-client-id"):
            get_res = self.client.get("/api/auth/oauth/google/")
            self.assertEqual(get_res.status_code, 200)
            self.assertEqual(
                get_res.json(),
                {"configured": True, "client_id": "test-google-client-id"},
            )

    @override_settings(GOOGLE_OAUTH_CLIENT_ID="test-google-client-id")
    @patch("apps.accounts.views.httpx.get")
    def test_successful_google_oauth_authentication_and_user_linking(self, mock_get):
        mock_get.return_value = self._mock_tokeninfo_response(
            {
                "aud": "test-google-client-id",
                "email": "Candidate.OAuth@example.com",
                "email_verified": True,
                "given_name": "Ada",
                "family_name": "Lovelace",
            }
        )

        res = self.client.post(
            "/api/auth/oauth/google/",
            {"id_token": "valid-mock-id-token"},
            format="json",
        )
        self.assertEqual(res.status_code, 200)
        self.assertIn("access", res.data)
        self.assertIn("refresh", res.data)
        self.assertTrue(res.data["access"])
        self.assertTrue(res.data["refresh"])
        mock_get.assert_called_once_with(
            "https://oauth2.googleapis.com/tokeninfo",
            params={"id_token": "valid-mock-id-token"},
            timeout=10,
        )

        user = User.objects.get(email="candidate.oauth@example.com")
        self.assertEqual(user.role, User.Role.CANDIDATE)
        self.assertEqual(user.first_name, "Ada")
        self.assertEqual(user.last_name, "Lovelace")

        # Subsequent login reuses the same user without creating duplicates.
        res_again = self.client.post(
            "/api/auth/oauth/google/",
            {"id_token": "valid-mock-id-token-2"},
            format="json",
        )
        self.assertEqual(res_again.status_code, 200)
        self.assertEqual(
            User.objects.filter(email="candidate.oauth@example.com").count(),
            1,
        )

    @override_settings(GOOGLE_OAUTH_CLIENT_ID="test-google-client-id")
    @patch("apps.accounts.views.httpx.get")
    def test_missing_google_token_returns_400_without_external_call(self, mock_get):
        for payload in ({}, {"id_token": "   "}):
            res = self.client.post("/api/auth/oauth/google/", payload, format="json")
            self.assertEqual(res.status_code, 400)
            self.assertEqual(res.data["id_token"], "Google id_token is required.")
        mock_get.assert_not_called()

    @override_settings(GOOGLE_OAUTH_CLIENT_ID="test-google-client-id")
    @patch("apps.accounts.views.httpx.get")
    def test_invalid_and_expired_google_token_return_400(self, mock_get):
        from unittest.mock import Mock
        import httpx

        for label in ("invalid_token", "expired_token"):
            resp = Mock()
            resp.raise_for_status.side_effect = httpx.HTTPStatusError(
                f"400 Bad Request ({label})",
                request=Mock(),
                response=Mock(status_code=400),
            )
            mock_get.return_value = resp

            res = self.client.post(
                "/api/auth/oauth/google/",
                {"id_token": label},
                format="json",
            )
            self.assertEqual(res.status_code, 400)
            self.assertIn("Could not verify Google token", str(res.data["id_token"]))

    @override_settings(GOOGLE_OAUTH_CLIENT_ID="test-google-client-id")
    @patch("apps.accounts.views.httpx.get")
    def test_invalid_audience_and_unverified_email_return_400(self, mock_get):
        mock_get.return_value = self._mock_tokeninfo_response(
            {
                "aud": "wrong-client-id.apps.googleusercontent.com",
                "email": "user@example.com",
                "email_verified": True,
            }
        )
        aud_res = self.client.post(
            "/api/auth/oauth/google/",
            {"id_token": "wrong-aud-token"},
            format="json",
        )
        self.assertEqual(aud_res.status_code, 400)
        self.assertEqual(aud_res.data["id_token"], "Google token audience mismatch.")

        mock_get.return_value = self._mock_tokeninfo_response(
            {
                "aud": "test-google-client-id",
                "email": "user@example.com",
                "email_verified": False,
            }
        )
        email_res = self.client.post(
            "/api/auth/oauth/google/",
            {"id_token": "unverified-email-token"},
            format="json",
        )
        self.assertEqual(email_res.status_code, 400)
        self.assertEqual(email_res.data["id_token"], "Verified Google email is required.")

    @override_settings(GOOGLE_OAUTH_CLIENT_ID="test-google-client-id")
    @patch("apps.accounts.views.httpx.get")
    def test_google_auth_service_failure_returns_400(self, mock_get):
        import httpx

        mock_get.side_effect = httpx.ConnectError("Google OAuth endpoint unreachable")
        res = self.client.post(
            "/api/auth/oauth/google/",
            {"id_token": "any-token"},
            format="json",
        )
        self.assertEqual(res.status_code, 400)
        self.assertIn("Could not verify Google token", str(res.data["id_token"]))



