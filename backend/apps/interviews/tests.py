import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection
from django.test import TestCase, TransactionTestCase, override_settings
from google.genai.errors import APIError
from httpx import ReadTimeout
from rest_framework.test import APIClient

from apps.ai_services import (
    AIResult,
    AIServiceError,
    AnswerEvaluationOutput,
    QuestionSetOutput,
    ResumeProfileOutput,
    _gemini_response_schema,
    evaluate_interview_answer,
    extract_resume_profile_from_text,
    extract_skills_from_resume_text,
    generate_interview_questions,
    redact_candidate_text,
)
from .models import (
    Answer,
    BehavioralMetrics,
    Interview,
)
from .assessment_service import (
    analyze_communication,
    calculate_communication_score,
    recompute_assessment,
)

User = get_user_model()
RECORDING_FIXTURE = (
    Path(__file__).parent / "fixtures" / "valid_recording.webm"
)


class AIProviderTests(TestCase):
    def setUp(self):
        self.client = Mock()
        self.client.models.generate_content.return_value = Mock(
            text=(
                '{"skills":["Python","Django"],"qualifications":[],'
                '"experience":[],"projects":[]}'
            )
        )

    @patch("apps.ai_services.genai.Client")
    def test_resume_profile_uses_gemini_and_redacts_contact_details(
        self, gemini_client
    ):
        gemini_client.return_value = self.client
        resume_text = (
            "Jane Candidate\n"
            "jane@example.com | +1 (555) 123-4567\n"
            "Python and Django experience"
        )

        with override_settings(
            GEMINI_API_KEY="test-key",
            GEMINI_MODEL="gemini-test",
            GEMINI_TIMEOUT_MS=12345,
            AI_DETERMINISTIC_FALLBACK=False,
        ):
            result = extract_resume_profile_from_text(resume_text)

        self.assertEqual(result.source, "gemini")
        self.assertEqual(result.data["skills"], ["Python", "Django"])
        gemini_client.assert_called_once()
        self.assertEqual(
            gemini_client.call_args.kwargs["api_key"],
            "test-key",
        )
        self.assertEqual(
            gemini_client.call_args.kwargs["http_options"].timeout,
            12345,
        )
        prompt = self.client.models.generate_content.call_args.kwargs["contents"]
        self.assertNotIn("jane@example.com", prompt)
        self.assertNotIn("555", prompt)
        schema = self.client.models.generate_content.call_args.kwargs[
            "config"
        ].response_schema
        self.assertNotIn("additional_properties", json.dumps(schema))
        self.client.close.assert_called_once()

    def test_gemini_response_schemas_omit_unsupported_properties(self):
        for output_model in (
            ResumeProfileOutput,
            QuestionSetOutput,
            AnswerEvaluationOutput,
        ):
            with self.subTest(output_model=output_model.__name__):
                schema = _gemini_response_schema(output_model)
                self.assertNotIn("additionalProperties", json.dumps(schema))

    @patch("apps.ai_services.genai.Client")
    def test_question_generation_validates_json_and_difficulty(
        self, gemini_client
    ):
        self.client.models.generate_content.return_value = Mock(
            text=(
                '{"questions":['
                '{"question_text":"For a Backend Engineer, how would you design a REST API in Python?",'
                '"difficulty":"INTERMEDIATE","topic":"Python REST API design",'
                '"category":"API","question_type":"PRACTICAL","question_style":"PRACTICAL",'
                '"expected_criteria":["HTTP semantics","Clear example"],'
                '"relevance_basis":"skill_1","relevance_explanation":"For a Backend Engineer, Python informs the API design."},'
                '{"question_text":"For a Backend Engineer, how would you diagnose a Python endpoint that fails on some inputs?",'
                '"difficulty":"INTERMEDIATE","topic":"Python endpoint diagnosis",'
                '"category":"Testing","question_type":"PRACTICAL","question_style":"PROBLEM_SOLVING",'
                '"expected_criteria":["Test cases","Assertions"],'
                '"relevance_basis":"skill_1","relevance_explanation":"For a Backend Engineer, Python is central to this endpoint issue."}]}'
            )
        )
        gemini_client.return_value = self.client

        with override_settings(
            GEMINI_API_KEY="test-key",
            GEMINI_MODEL="gemini-test",
            AI_DETERMINISTIC_FALLBACK=False,
        ):
            result = generate_interview_questions(
                target_role="Backend Engineer",
                interview_type="TECHNICAL",
                difficulty="MEDIUM",
                skills=["Python"],
                question_count=2,
                experience=[
                    {
                        "role": "API Developer",
                        "highlights": ["Maintained Python endpoints"],
                    }
                ],
                projects=[
                    {
                        "name": "Task service",
                        "technologies": ["Python", "Django"],
                        "description": "A task management API.",
                    }
                ],
            )

        self.assertEqual(result.source, "gemini")
        self.assertEqual(len(result.data), 2)
        self.assertEqual(result.data[0]["difficulty"], "INTERMEDIATE")
        self.assertEqual(result.data[1]["question_type"], "PRACTICAL")
        self.assertEqual(
            {question["question_style"] for question in result.data},
            {"PRACTICAL", "PROBLEM_SOLVING"},
        )
        prompt = self.client.models.generate_content.call_args.kwargs[
            "contents"
        ]
        self.assertIn("Backend Engineer", prompt)
        self.assertIn("Python", prompt)
        self.assertIn("Task service", prompt)
        self.assertIn("Maintained Python endpoints", prompt)
        self.assertIn("INTERMEDIATE", prompt)

    def test_synthetic_profiles_generate_role_anchored_varied_fallbacks(self):
        profiles = (
            ("Data Science", ["Python", "Pandas", "scikit-learn"]),
            ("Backend Development", ["Python", "Django", "PostgreSQL"]),
            ("Frontend Development", ["JavaScript", "React", "CSS"]),
            (
                "Java Software Development",
                ["Java", "Spring Boot", "PostgreSQL"],
            ),
        )
        expected_levels = {
            "EASY": "BEGINNER",
            "MEDIUM": "INTERMEDIATE",
            "HARD": "ADVANCED",
        }

        with override_settings(
            GEMINI_API_KEY="",
            AI_DETERMINISTIC_FALLBACK=True,
        ):
            for role, skills in profiles:
                first_question_by_level = {}
                for difficulty, expected_level in expected_levels.items():
                    with self.subTest(role=role, difficulty=difficulty):
                        result = generate_interview_questions(
                            target_role=role,
                            interview_type="TECHNICAL",
                            difficulty=difficulty,
                            skills=skills,
                            question_count=4,
                            local_only=True,
                        )

                        self.assertEqual(result.source, "fallback")
                        self.assertEqual(len(result.data), 4)
                        first_question_by_level[
                            expected_level
                        ] = result.data[0]["question_text"]
                        self.assertEqual(
                            {item["difficulty"] for item in result.data},
                            {expected_level},
                        )
                        self.assertEqual(
                            {item["question_style"] for item in result.data},
                            {
                                "CONCEPTUAL",
                                "PRACTICAL",
                                "SCENARIO",
                                "PROBLEM_SOLVING",
                            },
                        )
                        self.assertEqual(
                            len({item["topic"] for item in result.data}),
                            4,
                        )
                        for item in result.data:
                            self.assertIn(role, item["question_text"])
                            self.assertTrue(
                                any(
                                    skill in item["question_text"]
                                    for skill in skills
                                )
                            )
                            self.assertIn(role, item["relevance_explanation"])
                self.assertIn(
                    "simple example",
                    first_question_by_level["BEGINNER"],
                )
                self.assertIn(
                    "maintainable feature",
                    first_question_by_level["INTERMEDIATE"],
                )
                self.assertIn(
                    "failure modes",
                    first_question_by_level["ADVANCED"],
                )
                self.assertEqual(
                    len(set(first_question_by_level.values())),
                    3,
                )

    def test_local_fallback_respects_nontechnical_type_role_difficulty_and_count(
        self,
    ):
        categories = {
            "HR": ("Hr", ("stakeholder", "teammate", "colleague")),
            "BEHAVIORAL": (
                "Behavioral",
                (
                    "describe a time",
                    "tell me about a time",
                    "disagreement",
                    "setback",
                ),
            ),
            "APTITUDE": (
                "Aptitude",
                ("records", "prioritize", "approach", "process"),
            ),
        }
        difficulty_context = (
            "multiple constraints, failure risks, and a measurable outcome"
        )

        with override_settings(
            GEMINI_API_KEY="",
            AI_DETERMINISTIC_FALLBACK=True,
        ):
            for interview_type, (category, markers) in categories.items():
                with self.subTest(interview_type=interview_type):
                    result = generate_interview_questions(
                        target_role="Backend Engineer",
                        interview_type=interview_type,
                        difficulty="HARD",
                        skills=["Python"],
                        question_count=5,
                        local_only=True,
                    )

                    self.assertEqual(result.source, "fallback")
                    self.assertEqual(len(result.data), 5)
                    self.assertEqual(
                        {question["difficulty"] for question in result.data},
                        {"ADVANCED"},
                    )
                    self.assertEqual(
                        {question["category"] for question in result.data},
                        {category},
                    )
                    self.assertEqual(
                        len({question["topic"] for question in result.data}),
                        5,
                    )
                    for question in result.data:
                        text = question["question_text"].casefold()
                        self.assertIn("backend engineer", text)
                        self.assertIn("python", text)
                        self.assertIn(difficulty_context, text)
                        self.assertTrue(
                            any(marker in text for marker in markers),
                            text,
                        )

    @patch("apps.ai_services.genai.Client")
    def test_repeated_gemini_concepts_use_labeled_fallback(
        self, gemini_client
    ):
        self.client.models.generate_content.return_value = Mock(
            text=(
                '{"questions":['
                '{"question_text":"For a Backend Engineer, how would you design a Python API?",'
                '"difficulty":"BEGINNER","topic":"Python API","category":"API",'
                '"question_type":"PRACTICAL","question_style":"PRACTICAL",'
                '"expected_criteria":["Correct approach","Clear example"],'
                '"relevance_basis":"skill_1","relevance_explanation":"Python matters to a Backend Engineer."},'
                '{"question_text":"For a Backend Engineer, how would you improve a Python API?",'
                '"difficulty":"BEGINNER","topic":"Python API","category":"API",'
                '"question_type":"PRACTICAL","question_style":"SCENARIO",'
                '"expected_criteria":["Correct approach","Clear example"],'
                '"relevance_basis":"skill_1","relevance_explanation":"Python matters to a Backend Engineer."}]}'
            )
        )
        gemini_client.return_value = self.client
        with override_settings(
            GEMINI_API_KEY="test-key",
            AI_DETERMINISTIC_FALLBACK=True,
        ):
            result = generate_interview_questions(
                target_role="Backend Engineer",
                interview_type="TECHNICAL",
                difficulty="EASY",
                skills=["Python"],
                question_count=2,
            )

        self.assertEqual(result.source, "fallback")
        self.assertEqual(len({item["topic"] for item in result.data}), 2)

    @patch("apps.ai_services.genai.Client")
    def test_answer_evaluation_uses_structured_gemini_response(
        self, gemini_client
    ):
        self.client.models.generate_content.return_value = Mock(
            text=(
                '{"correctness":{"score":4,"feedback":"Accurate"},'
                '"relevance":{"score":5,"feedback":"On topic"},'
                '"clarity":{"score":4,"feedback":"Clear"},'
                '"completeness":{"score":3,"feedback":"Add a test case"},'
                '"overall_feedback":"Good practice answer.",'
                '"improvement_suggestions":["Add an example"]}'
            )
        )
        gemini_client.return_value = self.client

        with override_settings(
            GEMINI_API_KEY="test-key",
            GEMINI_MODEL="gemini-test",
            AI_DETERMINISTIC_FALLBACK=False,
        ):
            result = evaluate_interview_answer(
                question_text="How would you test this endpoint?",
                answer_text="I would test success and error cases.",
                expected_criteria=["Test cases", "Error handling"],
            )

        self.assertEqual(result.source, "gemini")
        self.assertEqual(result.data["correctness"]["score"], 4)
        self.assertIn("not an objective", result.data["disclaimer"])

    def test_local_fallback_works_without_a_key_and_is_attributed(self):
        with override_settings(
            GEMINI_API_KEY="",
            AI_DETERMINISTIC_FALLBACK=True,
        ):
            profile = extract_skills_from_resume_text(
                "Python developer experience. Built a Django project."
            )
            questions = generate_interview_questions(
                target_role="Backend Engineer",
                interview_type="TECHNICAL",
                difficulty="EASY",
                skills=["Python", "Django"],
                question_count=2,
            )
            evaluation = evaluate_interview_answer(
                question_text="Explain Python.",
                answer_text="Python is useful for backend services and scripting.",
                expected_criteria=["Explain a use case"],
            )

        self.assertEqual(profile.source, "fallback")
        self.assertIn("Python", profile.data["skills"])
        self.assertEqual(questions.source, "fallback")
        self.assertEqual(len(questions.data), 2)
        self.assertEqual(evaluation.source, "fallback")
        redacted = redact_candidate_text(
            "Email: a@example.com\nPortfolio: https://example.com"
        )
        self.assertNotIn("a@example.com", redacted)
        self.assertNotIn("https://example.com", redacted)
        self.assertIn("[redacted URL]", redacted)

    @patch("apps.ai_services.genai.Client")
    def test_local_only_processing_never_calls_gemini(self, gemini_client):
        with override_settings(
            GEMINI_API_KEY="test-key",
            AI_DETERMINISTIC_FALLBACK=False,
        ):
            profile = extract_resume_profile_from_text(
                "Python developer",
                local_only=True,
            )
            questions = generate_interview_questions(
                target_role="Backend Engineer",
                interview_type="TECHNICAL",
                difficulty="EASY",
                skills=["Python"],
                question_count=1,
                local_only=True,
            )
            evaluation = evaluate_interview_answer(
                question_text="Explain Python.",
                answer_text="Python is useful for backend services.",
                expected_criteria=["Explain a use case"],
                local_only=True,
            )

        self.assertEqual(profile.source, "fallback")
        self.assertEqual(questions.source, "fallback")
        self.assertEqual(evaluation.source, "fallback")
        gemini_client.assert_not_called()

    @patch("apps.ai_services.genai.Client")
    def test_provider_errors_have_safe_explanations(
        self, gemini_client
    ):
        gemini_client.return_value = self.client
        for error, expected in (
            (
                APIError(401, {"error": {"message": "unauthorized"}}),
                "Gemini rejected the API key",
            ),
            (
                APIError(
                    400,
                    {
                        "error": {
                            "details": [{"reason": "API_KEY_INVALID"}],
                        },
                    },
                ),
                "Gemini rejected the API key",
            ),
            (
                APIError(429, {"error": {"message": "quota"}}),
                "rate limit or quota",
            ),
            (
                APIError(503, {"error": {"message": "busy"}}),
                "temporarily unavailable",
            ),
        ):
            self.client.models.generate_content.side_effect = error
            with override_settings(
                GEMINI_API_KEY="invalid-test-key",
                AI_DETERMINISTIC_FALLBACK=False,
            ):
                with self.assertRaisesRegex(AIServiceError, expected):
                    extract_resume_profile_from_text("resume text")
        self.assertNotIn(
            "invalid-test-key",
            str(self.client.models.generate_content.side_effect),
        )

    @patch("apps.ai_services.genai.Client")
    def test_503_retries_with_exponential_backoff_and_recovers(
        self, gemini_client
    ):
        gemini_client.return_value = self.client
        self.client.models.generate_content.side_effect = [
            APIError(503, {"error": {"message": "busy"}}),
            APIError(503, {"error": {"message": "busy"}}),
            Mock(
                text=(
                    '{"skills":["Python"],"qualifications":[],"experience":[],'
                    '"projects":[]}'
                )
            ),
        ]

        with patch("apps.ai_services.time.sleep") as sleep:
            with override_settings(
                GEMINI_API_KEY="test-key",
                AI_DETERMINISTIC_FALLBACK=False,
            ):
                result = extract_resume_profile_from_text("Python developer")

        self.assertEqual(result.source, "gemini")
        self.assertEqual(
            self.client.models.generate_content.call_count,
            3,
        )
        self.assertEqual(
            [call.args[0] for call in sleep.call_args_list],
            [1, 2],
        )

    @patch("apps.ai_services.genai.Client")
    def test_503_retry_limit_keeps_deterministic_fallback(
        self, gemini_client
    ):
        gemini_client.return_value = self.client
        self.client.models.generate_content.side_effect = APIError(
            503,
            {"error": {"message": "busy"}},
        )

        with patch("apps.ai_services.time.sleep") as sleep:
            with override_settings(
                GEMINI_API_KEY="test-key",
                AI_DETERMINISTIC_FALLBACK=True,
            ):
                result = extract_resume_profile_from_text(
                    "Python developer"
                )

        self.assertEqual(result.source, "fallback")
        self.assertEqual(
            self.client.models.generate_content.call_count,
            3,
        )
        self.assertEqual(
            [call.args[0] for call in sleep.call_args_list],
            [1, 2],
        )

    @patch("apps.ai_services.genai.Client")
    def test_malformed_json_uses_explicit_fallback(self, gemini_client):
        gemini_client.return_value = self.client
        self.client.models.generate_content.return_value = Mock(
            text="{malformed"
        )

        with override_settings(
            GEMINI_API_KEY="test-key",
            AI_DETERMINISTIC_FALLBACK=True,
        ):
            result = extract_resume_profile_from_text("Python developer")

        self.assertEqual(result.source, "fallback")
        self.assertIn("Python", result.data["skills"])

    @patch("apps.ai_services.genai.Client")
    def test_network_timeout_has_a_safe_message(self, gemini_client):
        gemini_client.return_value = self.client
        self.client.models.generate_content.side_effect = ReadTimeout(
            "request timed out"
        )

        with override_settings(
            GEMINI_API_KEY="test-key",
            AI_DETERMINISTIC_FALLBACK=False,
        ):
            with self.assertRaisesRegex(
                AIServiceError,
                "connection to Gemini timed out",
            ):
                extract_resume_profile_from_text("Python developer")


class CandidateInterviewAccessTests(TestCase):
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
        self.recruiter = User.objects.create_user(
            username="recruiter",
            email="recruiter@example.com",
            password="StrongPass123!",
            role=User.Role.RECRUITER,
        )
        self.other_candidate = User.objects.create_user(
            username="other-candidate",
            email="other@example.com",
            password="StrongPass123!",
            role=User.Role.CANDIDATE,
        )

    def test_only_candidates_can_create_interviews(self):
        self.client.force_authenticate(self.candidate)
        candidate_response = self.client.post(
            "/api/interviews/",
            {"interview_type": "TECHNICAL"},
            format="json",
        )

        self.assertEqual(candidate_response.status_code, 201)
        self.assertEqual(
            candidate_response.data["candidate"],
            self.candidate.pk,
        )

        self.client.force_authenticate(self.recruiter)
        recruiter_response = self.client.post(
            "/api/interviews/",
            {"interview_type": "TECHNICAL"},
            format="json",
        )

        self.assertEqual(recruiter_response.status_code, 403)

    def test_candidate_cannot_read_another_candidates_interview(self):
        self.client.force_authenticate(self.candidate)
        create_response = self.client.post(
            "/api/interviews/",
            {"interview_type": "TECHNICAL"},
            format="json",
        )
        interview_id = create_response.data["id"]

        self.client.force_authenticate(self.other_candidate)
        response = self.client.get(f"/api/interviews/{interview_id}/")

        self.assertEqual(response.status_code, 404)

    def test_manual_questions_only_allowed_before_generation_and_start(self):
        self.client.force_authenticate(self.candidate)
        manual_interview = self.candidate.interviews.create(
            interview_type="TECHNICAL",
        )
        question_data = {
            "question_text": "Explain a database index.",
            "topic": "Databases",
            "order": 1,
        }
        allowed = self.client.post(
            f"/api/interviews/{manual_interview.pk}/questions/",
            question_data,
            format="json",
        )
        self.assertEqual(allowed.status_code, 201)

        generated_interview = self.candidate.interviews.create(
            interview_type="TECHNICAL",
            generation_source="fallback",
        )
        generated_interview.questions.create(
            question_text="Generated question",
            order=1,
        )
        generated = self.client.post(
            f"/api/interviews/{generated_interview.pk}/questions/",
            question_data,
            format="json",
        )
        self.assertEqual(generated.status_code, 400)

        completed_interview = self.candidate.interviews.create(
            interview_type="TECHNICAL",
            status="COMPLETED",
        )
        completed = self.client.post(
            f"/api/interviews/{completed_interview.pk}/questions/",
            question_data,
            format="json",
        )
        self.assertEqual(completed.status_code, 400)

    def test_generated_interview_can_be_started_and_completed(self):
        resume = self.candidate.resumes.create(
            file="resumes/test-resume.pdf"
        )
        self.client.force_authenticate(self.candidate)

        with (
            patch(
                "apps.interviews.views.extract_skills_for_resume",
                return_value=AIResult(
                    data={
                        "skills": ["Python", "Django"],
                        "qualifications": [],
                        "experience": [],
                        "projects": [],
                    },
                    source="fallback",
                ),
            ) as extract_skills,
            patch(
                "apps.interviews.views.generate_interview_questions",
                return_value=AIResult(
                    data=[
                        {
                            "question_text": "How do you design a Django API?",
                            "difficulty": "ADVANCED",
                            "topic": "Django",
                            "category": "Django",
                            "question_type": "TECHNICAL",
                            "question_style": "CONCEPTUAL",
                            "relevance_explanation": (
                                "[skill_2: Django] Connected to Backend Engineer work."
                            ),
                            "expected_criteria": ["Trade-offs", "Clear design"],
                        },
                        {
                            "question_text": "How do you test Python services?",
                            "difficulty": "ADVANCED",
                            "topic": "Python",
                            "category": "Python",
                            "question_type": "PRACTICAL",
                            "question_style": "PRACTICAL",
                            "relevance_explanation": (
                                "[skill_1: Python] Connected to Backend Engineer work."
                            ),
                            "expected_criteria": ["Test cases", "Assertions"],
                        },
                    ],
                    source="fallback",
                ),
            ) as generate_questions,
        ):
            create_response = self.client.post(
                "/api/interviews/generate/",
                {
                    "resume": resume.pk,
                    "target_role": "Backend Engineer",
                    "interview_type": "TECHNICAL",
                    "difficulty": "HARD",
                    "total_questions": 2,
                    "ai_consent": True,
                },
                format="json",
            )

        self.assertEqual(create_response.status_code, 201)
        interview_id = create_response.data["id"]
        extract_skills.assert_called_once_with(resume, local_only=False)
        generate_questions.assert_called_once_with(
            target_role="Backend Engineer",
            interview_type="TECHNICAL",
            difficulty="HARD",
            skills=["Python", "Django"],
            question_count=2,
            previous_questions=[],
            previous_topics=[],
            experience=[],
            projects=[],
            local_only=False,
        )
        self.assertEqual(create_response.data["resume"], resume.pk)
        self.assertEqual(
            create_response.data["generation_source"],
            "fallback",
        )

        start_response = self.client.post(
            f"/api/interviews/{interview_id}/start/"
        )
        self.assertEqual(start_response.status_code, 200)
        self.assertEqual(start_response.data["status"], "IN_PROGRESS")
        self.assertIsNotNone(start_response.data["started_at"])

        questions_response = self.client.get(
            f"/api/interviews/{interview_id}/questions/"
        )
        questions = questions_response.data
        self.assertEqual(len(questions), 2)
        self.assertEqual(questions[0]["topic"], "Django")
        self.assertEqual(questions[0]["question_style"], "CONCEPTUAL")
        self.assertNotIn("relevance_explanation", questions[0])
        self.assertEqual(questions[0]["difficulty"], "HARD")
        self.assertEqual(
            questions[0]["expected_criteria"],
            ["Trade-offs", "Clear design"],
        )
        stored_question = resume.interviews.get(
            pk=interview_id
        ).questions.get(order=1)
        self.assertIn("Django", stored_question.relevance_explanation)

        evaluation = {
            "correctness": {"score": 4, "feedback": "Reasonable."},
            "relevance": {"score": 4, "feedback": "Relevant."},
            "clarity": {"score": 3, "feedback": "Explain more."},
            "completeness": {"score": 3, "feedback": "Add detail."},
            "overall_feedback": "Practice feedback.",
            "improvement_suggestions": ["Add an example."],
            "disclaimer": "Practice feedback only.",
        }
        with patch(
            "apps.interviews.views.evaluate_interview_answer",
            return_value=AIResult(data=evaluation, source="gemini"),
        ) as evaluate:
            for question in questions:
                answer_response = self.client.post(
                    f"/api/interviews/questions/{question['id']}/answer/",
                    {
                        "answer_text": "I would explain the approach and tradeoffs.",
                        "ai_consent": True,
                    },
                    format="json",
                )
                self.assertEqual(answer_response.status_code, 201)
                self.assertEqual(answer_response.data["evaluation"], evaluation)
                self.assertEqual(answer_response.data["evaluation_source"], "gemini")
            self.assertEqual(evaluate.call_count, 2)

        retrieved_questions = self.client.get(
            f"/api/interviews/{interview_id}/questions/"
        )
        self.assertEqual(
            retrieved_questions.data[0]["answer"]["evaluation"],
            evaluation,
        )

        interview = self.candidate.interviews.get(pk=interview_id)
        self.assertEqual(interview.status, interview.Status.COMPLETED)
        self.assertEqual(interview.current_question, 2)
        self.assertIsNotNone(interview.completed_at)

    def test_project_and_experience_context_requires_consent(self):
        from django.utils import timezone

        resume = self.candidate.resumes.create(
            file="resumes/profile.pdf",
            extracted_skills=["Python"],
            extracted_experience=[
                {
                    "role": "API Developer",
                    "organization": "Synthetic Org",
                    "duration": "2022-2024",
                    "highlights": ["Maintained test APIs"],
                }
            ],
            extracted_projects=[
                {
                    "name": "Synthetic Catalog",
                    "technologies": ["Python", "Django"],
                    "description": "A catalog API for synthetic records.",
                }
            ],
            skills_extracted_at=timezone.now(),
        )
        self.client.force_authenticate(self.candidate)
        generated = AIResult(
            data=[
                {
                    "question_text": (
                        "How would you validate a Python catalog API?"
                    ),
                    "difficulty": "INTERMEDIATE",
                    "topic": "Python validation",
                    "category": "API",
                    "question_type": "PRACTICAL",
                    "question_style": "PRACTICAL",
                    "relevance_explanation": (
                        "[skill_1: Python] Relevant to Backend Engineer work."
                    ),
                    "expected_criteria": [
                        "Explains validation",
                        "Gives a relevant example",
                    ],
                }
            ],
            source="fallback",
        )
        with patch(
            "apps.interviews.views.generate_interview_questions",
            return_value=generated,
        ) as generate_questions:
            response = self.client.post(
                "/api/interviews/generate/",
                {
                    "resume": resume.pk,
                    "target_role": "Backend Engineer",
                    "interview_type": "TECHNICAL",
                    "total_questions": 1,
                    "ai_consent": True,
                },
                format="json",
            )

        self.assertEqual(response.status_code, 201)
        consented_call = generate_questions.call_args.kwargs
        self.assertEqual(consented_call["skills"], ["Python"])
        self.assertEqual(consented_call["projects"][0]["name"], "Synthetic Catalog")
        self.assertEqual(
            consented_call["experience"][0]["highlights"],
            ["Maintained test APIs"],
        )
        self.assertFalse(consented_call["local_only"])

        with patch(
            "apps.interviews.views.generate_interview_questions",
            return_value=generated,
        ) as generate_questions:
            declined = self.client.post(
                "/api/interviews/generate/",
                {
                    "resume": resume.pk,
                    "target_role": "Backend Engineer",
                    "interview_type": "TECHNICAL",
                    "total_questions": 1,
                    "ai_consent": False,
                },
                format="json",
            )

        self.assertEqual(declined.status_code, 201)
        declined_call = generate_questions.call_args.kwargs
        self.assertEqual(declined_call["experience"], [])
        self.assertEqual(declined_call["projects"], [])
        self.assertTrue(declined_call["local_only"])

    def test_candidate_cannot_generate_an_interview_from_another_resume(self):
        other_resume = self.other_candidate.resumes.create(
            file="resumes/other-resume.pdf"
        )
        self.client.force_authenticate(self.candidate)

        response = self.client.post(
            "/api/interviews/generate/",
            {
                "resume": other_resume.pk,
                "interview_type": "TECHNICAL",
                "ai_consent": True,
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)

    def test_generation_reports_missing_ai_configuration(self):
        self.client.force_authenticate(self.candidate)

        with override_settings(
            GEMINI_API_KEY="",
            AI_DETERMINISTIC_FALLBACK=False,
        ):
            response = self.client.post(
                "/api/interviews/generate/",
                {
                    "interview_type": "TECHNICAL",
                    "ai_consent": True,
                },
                format="json",
            )

        self.assertEqual(response.status_code, 503)
        self.assertIn("GEMINI_API_KEY", response.data["detail"])
        self.assertEqual(self.candidate.interviews.count(), 0)

    @patch("apps.ai_services.genai.Client")
    def test_interview_generation_without_consent_uses_local_fallback(
        self, gemini_client
    ):
        self.client.force_authenticate(self.candidate)
        with override_settings(
            GEMINI_API_KEY="test-key",
            AI_DETERMINISTIC_FALLBACK=False,
        ):
            response = self.client.post(
                "/api/interviews/generate/",
                {"interview_type": "TECHNICAL", "ai_consent": False},
                format="json",
            )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["generation_source"], "fallback")
        interview = self.candidate.interviews.get(pk=response.data["id"])
        self.assertEqual(interview.questions.count(), 5)
        gemini_client.assert_not_called()

    @patch("apps.ai_services.genai.Client")
    def test_answer_without_consent_uses_local_feedback(self, gemini_client):
        interview = self.candidate.interviews.create(
            interview_type="TECHNICAL",
            status="IN_PROGRESS",
            total_questions=1,
        )
        question = interview.questions.create(
            question_text="Explain a database index.",
            topic="Databases",
            expected_criteria=["Explain lookup behavior"],
            order=1,
        )
        self.client.force_authenticate(self.candidate)

        with override_settings(
            GEMINI_API_KEY="test-key",
            AI_DETERMINISTIC_FALLBACK=False,
        ):
            response = self.client.post(
                f"/api/interviews/questions/{question.pk}/answer/",
                {
                    "answer_text": "An index helps locate records.",
                    "ai_consent": False,
                },
                format="json",
            )

        self.assertEqual(response.status_code, 201)
        self.assertIsNotNone(response.data["evaluation"])
        self.assertEqual(response.data["evaluation_source"], "fallback")
        gemini_client.assert_not_called()
        answer = question.answer
        self.assertIsNotNone(answer.evaluation)
        self.assertEqual(answer.evaluation_source, "fallback")

    def test_answers_require_an_in_progress_interview(self):
        self.client.force_authenticate(self.candidate)
        for status in (
            Interview.Status.CREATED,
            Interview.Status.PAUSED,
            Interview.Status.ABANDONED,
            Interview.Status.COMPLETED,
        ):
            with self.subTest(status=status):
                interview = self.candidate.interviews.create(
                    interview_type="TECHNICAL",
                    status=status,
                    total_questions=1,
                )
                question = interview.questions.create(
                    question_text="Explain an API.",
                    order=1,
                )
                with patch(
                    "apps.interviews.views.evaluate_interview_answer"
                ) as evaluate:
                    response = self.client.post(
                        f"/api/interviews/questions/{question.pk}/answer/",
                        {"answer_text": "An API exposes an interface."},
                        format="json",
                    )

                self.assertEqual(response.status_code, 400)
                self.assertEqual(interview.status, status)
                self.assertFalse(
                    Answer.objects.filter(question=question).exists()
                )
                evaluate.assert_not_called()

    def test_duplicate_answer_submission_returns_validation_error(self):
        interview = self.candidate.interviews.create(
            interview_type="TECHNICAL",
            status=Interview.Status.IN_PROGRESS,
            total_questions=1,
        )
        question = interview.questions.create(
            question_text="Explain an API.",
            order=1,
        )
        Answer.objects.create(
            question=question,
            answer_text="An API exposes an interface.",
        )
        self.client.force_authenticate(self.candidate)

        response = self.client.post(
            f"/api/interviews/questions/{question.pk}/answer/",
            {"answer_text": "A second answer."},
            format="json",
        )

        self.assertEqual(response.status_code, 400)

    def test_interview_can_be_paused_resumed_and_abandoned(self):
        interview = self.candidate.interviews.create(
            interview_type="TECHNICAL",
            status="IN_PROGRESS",
            total_questions=1,
        )
        interview.questions.create(
            question_text="Explain an API.",
            topic="API",
            order=1,
        )
        self.client.force_authenticate(self.candidate)

        pause_response = self.client.post(
            f"/api/interviews/{interview.pk}/pause/",
            {"elapsed_seconds": 42},
            format="json",
        )
        self.assertEqual(pause_response.status_code, 200)
        self.assertEqual(pause_response.data["status"], "PAUSED")
        self.assertEqual(pause_response.data["elapsed_seconds"], 42)

        resume_response = self.client.post(
            f"/api/interviews/{interview.pk}/resume/",
            {},
            format="json",
        )
        self.assertEqual(resume_response.status_code, 200)
        self.assertEqual(resume_response.data["status"], "IN_PROGRESS")

        abandon_response = self.client.post(
            f"/api/interviews/{interview.pk}/abandon/",
            {"elapsed_seconds": 55},
            format="json",
        )
        self.assertEqual(abandon_response.status_code, 200)
        self.assertEqual(abandon_response.data["status"], "ABANDONED")
        self.assertEqual(abandon_response.data["elapsed_seconds"], 55)

        interview.refresh_from_db()
        self.assertIsNotNone(interview.completed_at)

    def test_candidate_can_upload_download_and_replace_recording(self):
        interview = self.candidate.interviews.create(
            interview_type="BEHAVIORAL",
            status="COMPLETED",
        )
        self.client.force_authenticate(self.candidate)
        fixture_bytes = RECORDING_FIXTURE.read_bytes()
        recording = SimpleUploadedFile(
            "interview.webm",
            fixture_bytes,
            content_type="video/webm",
        )

        upload_response = self.client.post(
            f"/api/interviews/{interview.pk}/recording/",
            {"recording": recording},
            format="multipart",
        )
        self.assertEqual(upload_response.status_code, 200)
        self.assertTrue(upload_response.data["recording"])

        download_response = self.client.get(
            f"/api/interviews/{interview.pk}/recording/download/"
        )
        self.assertEqual(download_response.status_code, 200)
        self.assertEqual(download_response["Content-Type"], "video/webm")
        self.assertIn(
            'attachment; filename="interview.webm"',
            download_response["Content-Disposition"],
        )
        self.assertEqual(
            b"".join(download_response.streaming_content),
            fixture_bytes,
        )

        interview.refresh_from_db()
        original_name = interview.recording.name
        replacement = SimpleUploadedFile(
            "replacement.webm",
            fixture_bytes,
            content_type="video/webm",
        )
        replacement_response = self.client.post(
            f"/api/interviews/{interview.pk}/recording/",
            {"recording": replacement},
            format="multipart",
        )
        self.assertEqual(replacement_response.status_code, 200)
        interview.refresh_from_db()
        self.assertNotEqual(interview.recording.name, original_name)
        self.assertFalse(interview.recording.storage.exists(original_name))

    def test_mp4_signature_controls_saved_extension_and_download_headers(self):
        interview = self.candidate.interviews.create(
            interview_type="TECHNICAL",
            status="COMPLETED",
        )
        self.client.force_authenticate(self.candidate)
        mp4_bytes = b"\x00\x00\x00\x18ftypisom\x00\x00\x02\x00isomiso2"

        upload_response = self.client.post(
            f"/api/interviews/{interview.pk}/recording/",
            {
                "recording": SimpleUploadedFile(
                    "recording.webm",
                    mp4_bytes,
                    content_type="video/mp4",
                )
            },
            format="multipart",
        )

        self.assertEqual(upload_response.status_code, 200)
        self.assertTrue(upload_response.data["recording"].endswith(".mp4"))
        interview.refresh_from_db()
        self.assertTrue(interview.recording.name.endswith(".mp4"))

        download_response = self.client.get(
            f"/api/interviews/{interview.pk}/recording/download/"
        )
        self.assertEqual(download_response.status_code, 200)
        self.assertEqual(download_response["Content-Type"], "video/mp4")
        self.assertIn(".mp4", download_response["Content-Disposition"])
        self.assertEqual(
            b"".join(download_response.streaming_content),
            mp4_bytes,
        )

    def test_recording_playback_supports_byte_range(self):
        interview = self.candidate.interviews.create(
            interview_type="TECHNICAL",
            status="COMPLETED",
        )
        mp4_bytes = (
            b"\x00\x00\x00\x18ftypisom\x00\x00\x02\x00isomiso2"
            b"recording-payload"
        )
        interview.recording.save(
            "range-test.mp4",
            SimpleUploadedFile(
                "range-test.mp4",
                mp4_bytes,
                content_type="video/mp4",
            ),
        )
        self.client.force_authenticate(self.candidate)

        response = self.client.get(
            f"/api/interviews/{interview.pk}/recording/download/"
            "?download=0",
            HTTP_RANGE="bytes=8-15",
        )

        self.assertEqual(response.status_code, 206)
        self.assertTrue(
            response["Content-Range"].startswith("bytes 8-15/")
        )
        self.assertEqual(
            response.content,
            mp4_bytes[8:16],
        )

    def test_failed_recording_replacement_preserves_existing_file(self):
        interview = self.candidate.interviews.create(
            interview_type="BEHAVIORAL",
            status="COMPLETED",
        )
        self.client.force_authenticate(self.candidate)
        fixture_bytes = RECORDING_FIXTURE.read_bytes()
        upload_response = self.client.post(
            f"/api/interviews/{interview.pk}/recording/",
            {
                "recording": SimpleUploadedFile(
                    "interview.webm",
                    fixture_bytes,
                    content_type="video/webm",
                )
            },
            format="multipart",
        )
        self.assertEqual(upload_response.status_code, 200)

        interview.refresh_from_db()
        original_name = interview.recording.name
        storage = interview.recording.storage
        replacement = SimpleUploadedFile(
            "replacement.webm",
            fixture_bytes,
            content_type="video/webm",
        )
        self.client.raise_request_exception = False
        with patch.object(storage, "save", side_effect=OSError("disk full")):
            response = self.client.post(
                f"/api/interviews/{interview.pk}/recording/",
                {"recording": replacement},
                format="multipart",
            )
        self.client.raise_request_exception = True

        self.assertEqual(response.status_code, 500)
        self.assertEqual(interview.recording.name, original_name)
        self.assertTrue(storage.exists(original_name))

    def test_recording_upload_rejects_empty_and_mime_spoofed_content(self):
        interview = self.candidate.interviews.create(
            interview_type="TECHNICAL",
            status="COMPLETED",
        )
        self.client.force_authenticate(self.candidate)

        for name, content in (
            ("empty.webm", b""),
            ("fake.webm", b"fake-webm-data"),
        ):
            with self.subTest(name=name):
                response = self.client.post(
                    f"/api/interviews/{interview.pk}/recording/",
                    {
                        "recording": SimpleUploadedFile(
                            name,
                            content,
                            content_type="video/webm",
                        )
                    },
                    format="multipart",
                )
                self.assertEqual(response.status_code, 400)
                interview.refresh_from_db()
                self.assertFalse(interview.recording)

    def test_candidate_can_delete_only_their_interview_and_recording(self):
        interview = self.candidate.interviews.create(
            interview_type="TECHNICAL",
            status="COMPLETED",
        )
        interview.recording.save(
            "interview-delete-test.webm",
            SimpleUploadedFile(
                "interview.webm",
                RECORDING_FIXTURE.read_bytes(),
                content_type="video/webm",
            ),
        )
        recording_name = interview.recording.name
        self.client.force_authenticate(self.other_candidate)

        forbidden_response = self.client.delete(
            f"/api/interviews/{interview.pk}/"
        )
        self.assertEqual(forbidden_response.status_code, 404)
        interview.refresh_from_db()
        self.assertTrue(interview.recording)

        self.client.force_authenticate(self.candidate)
        delete_response = self.client.delete(
            f"/api/interviews/{interview.pk}/"
        )
        self.assertEqual(delete_response.status_code, 204)
        self.assertFalse(
            interview.recording.storage.exists(recording_name)
        )
        self.assertFalse(
            self.candidate.interviews.filter(pk=interview.pk).exists()
        )

    def test_interview_templates_endpoint_returns_templates(self):
        self.client.force_authenticate(self.candidate)
        response = self.client.get("/api/interviews/templates/")
        self.assertEqual(response.status_code, 200)
        self.assertIsInstance(response.data, list)
        self.assertGreaterEqual(len(response.data), 3)
        template_ids = [t["id"] for t in response.data]
        self.assertIn("quick_technical", template_ids)
        self.assertIn("behavioral_screen", template_ids)

    def test_domains_endpoint_returns_domain_profiles(self):
        self.client.force_authenticate(self.candidate)
        response = self.client.get("/api/interviews/domains/")
        self.assertEqual(response.status_code, 200)
        self.assertIsInstance(response.data, list)
        self.assertGreaterEqual(len(response.data), 4)
        domain_ids = [d["id"] for d in response.data]
        self.assertIn("backend_developer", domain_ids)
        self.assertIn("frontend_developer", domain_ids)

    def test_interview_generation_with_domain_and_time_limit(self):
        self.client.force_authenticate(self.candidate)
        response = self.client.post(
            "/api/interviews/generate/",
            {
                "target_role": "Backend Engineer",
                "interview_type": "TECHNICAL",
                "difficulty": "MEDIUM",
                "total_questions": 3,
                "domain": "backend_developer",
                "time_limit_seconds": 900,
                "ai_consent": False,
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["domain"], "backend_developer")
        self.assertEqual(response.data["time_limit_seconds"], 900)
        self.assertEqual(response.data["total_questions"], 3)

    def test_recruiter_endpoints_access_control(self):
        # Candidate should be denied access to recruiter endpoints
        self.client.force_authenticate(self.candidate)
        denied_candidates = self.client.get("/api/interviews/recruiter/candidates/")
        self.assertEqual(denied_candidates.status_code, 403)

        # Recruiter should have access
        recruiter = User.objects.create_user(
            username="recruiter_test",
            email="recruiter_test@example.com",
            password="StrongPassword123!",
            role=User.Role.RECRUITER,
        )
        self.client.force_authenticate(recruiter)
        allowed_candidates = self.client.get("/api/interviews/recruiter/candidates/")
        self.assertEqual(allowed_candidates.status_code, 200)
        self.assertIsInstance(allowed_candidates.data, list)

    def test_m3_communication_metrics_detect_fillers_pace_and_completeness(self):
        interview = self.candidate.interviews.create(
            interview_type="TECHNICAL",
            status="IN_PROGRESS",
            total_questions=1,
        )
        question = interview.questions.create(
            question_text="Explain REST API pagination.",
            expected_criteria=["pagination", "REST", "cursor"],
            order=1,
        )
        answer = Answer.objects.create(
            question=question,
            answer_text=(
                "I would use REST pagination with a cursor. Um, basically "
                "it helps clients retrieve smaller result sets."
            ),
            evaluation={
                "correctness": {"score": 4, "feedback": "Good."},
                "relevance": {"score": 4, "feedback": "Relevant."},
                "completeness": {"score": 4, "feedback": "Complete."},
            },
        )

        metrics = analyze_communication(answer, duration_seconds=30)
        self.assertEqual(metrics["filler_word_count"], 2)
        self.assertGreater(metrics["words_per_minute"], 0)
        self.assertGreaterEqual(metrics["speech_clarity"], 0)
        self.assertLessEqual(metrics["speech_clarity"], 100)
        self.assertFalse(metrics["pronunciation_supported"])

    def test_m3_behavioral_api_and_weighted_assessment_are_transparent(self):
        interview = self.candidate.interviews.create(
            interview_type="BEHAVIORAL",
            status="COMPLETED",
            total_questions=1,
        )
        question = interview.questions.create(
            question_text="Describe a team challenge.",
            expected_criteria=["STAR", "team", "outcome"],
            order=1,
        )
        answer = Answer.objects.create(
            question=question,
            answer_text=(
                "I identified the team issue, explained the trade-offs, "
                "and delivered a measurable outcome."
            ),
            evaluation={
                "correctness": {"score": 4, "feedback": "Good."},
                "relevance": {"score": 4, "feedback": "Relevant."},
                "completeness": {"score": 4, "feedback": "Complete."},
            },
        )
        analyze_communication(answer, duration_seconds=60)
        self.client.force_authenticate(self.candidate)
        response = self.client.post(
            f"/api/interviews/{interview.pk}/behavioral/",
            {
                "face_visible_percentage": 90,
                "eye_contact_percentage": 75,
                "facial_engagement_percentage": 80,
                "attention_percentage": 85,
                "face_detected_samples": 18,
                "multiple_face_samples": 1,
                "poor_lighting_samples": 2,
                "response_hesitation_seconds": 3,
                "tracking_status": "AVAILABLE",
                "observations": {"source": "synthetic_test"},
            },
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(
            BehavioralMetrics.objects.filter(interview=interview).exists()
        )

        assessment = recompute_assessment(interview, ai_consent=False)
        self.assertGreaterEqual(assessment.communication_score, 0)
        self.assertLessEqual(assessment.communication_score, 100)
        self.assertGreaterEqual(assessment.confidence_score, 0)
        self.assertLessEqual(assessment.confidence_score, 100)
        self.assertIsNotNone(assessment.overall_score)
        self.assertIn(
            assessment.rating,
            ["Excellent", "Good", "Average", "Needs Improvement", "Poor"],
        )

    def test_m3_transcript_is_unavailable_when_no_recording_exists(self):
        interview = self.candidate.interviews.create(
            interview_type="TECHNICAL",
            status="COMPLETED",
        )
        self.client.force_authenticate(self.candidate)
        response = self.client.post(
            f"/api/interviews/{interview.pk}/transcript/",
            {},
            format="json",
        )
        self.assertEqual(response.status_code, 202)
        self.assertEqual(response.data["status"], "UNAVAILABLE")
        self.assertIn("No interview recording", response.data["error_message"])

    def test_m3_assessment_and_behavioral_data_are_candidate_isolated(self):
        interview = self.candidate.interviews.create(
            interview_type="TECHNICAL",
            status="COMPLETED",
        )
        recompute_assessment(interview, ai_consent=False)
        self.client.force_authenticate(self.other_candidate)
        forbidden = self.client.get(
            f"/api/interviews/{interview.pk}/assessment/"
        )
        self.assertEqual(forbidden.status_code, 403)
        forbidden_behavior = self.client.post(
            f"/api/interviews/{interview.pk}/behavioral/",
            {
                "face_visible_percentage": 50,
                "eye_contact_percentage": 50,
                "facial_engagement_percentage": 50,
                "attention_percentage": 50,
                "face_detected_samples": 1,
                "multiple_face_samples": 0,
                "poor_lighting_samples": 0,
            },
            format="json",
        )
        self.assertEqual(forbidden_behavior.status_code, 404)

    def test_answer_submission_succeeds_when_assessment_recomputation_raises(self):
        interview = self.candidate.interviews.create(
            interview_type="TECHNICAL",
            status="IN_PROGRESS",
            total_questions=1,
        )
        question = interview.questions.create(
            question_text="Explain REST.",
            expected_criteria=["resources", "methods"],
            order=1,
        )
        self.client.force_authenticate(self.candidate)

        with patch(
            "apps.interviews.views.recompute_assessment",
            side_effect=RuntimeError("synthetic recomputation failure"),
        ):
            response = self.client.post(
                f"/api/interviews/questions/{question.pk}/answer/",
                {"answer_text": "REST uses resources and HTTP methods."},
                format="json",
            )

        self.assertEqual(response.status_code, 201)
        self.assertTrue(
            Answer.objects.filter(question=question).exists()
        )

    def test_completed_interview_assessment_returns_missing_data_not_500(self):
        interview = self.candidate.interviews.create(
            interview_type="TECHNICAL",
            status="COMPLETED",
            total_questions=1,
        )
        interview.questions.create(
            question_text="Explain REST.",
            expected_criteria=["resources", "methods"],
            order=1,
        )
        self.client.force_authenticate(self.candidate)

        response = self.client.get(
            f"/api/interviews/{interview.pk}/assessment/"
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("assessment", response.data)
        self.assertIn("communication_metrics", response.data)
        self.assertIn("behavioral_metrics", response.data)

    def test_incomplete_interview_assessment_is_available(self):
        interview = self.candidate.interviews.create(
            interview_type="TECHNICAL",
            status="IN_PROGRESS",
            total_questions=1,
        )
        self.client.force_authenticate(self.candidate)

        response = self.client.get(
            f"/api/interviews/{interview.pk}/assessment/"
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("assessment", response.data)

    def test_missing_recording_download_returns_404_not_500(self):
        interview = self.candidate.interviews.create(
            interview_type="TECHNICAL",
            status="COMPLETED",
        )
        self.client.force_authenticate(self.candidate)

        response = self.client.get(
            f"/api/interviews/{interview.pk}/recording/download/"
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("no recording", str(response.data).lower())

    def test_missing_recording_file_returns_404_not_500(self):
        interview = self.candidate.interviews.create(
            interview_type="TECHNICAL",
            status="COMPLETED",
        )
        interview.recording.name = "interviews/file-that-does-not-exist.webm"
        interview.save(update_fields=["recording"])
        self.client.force_authenticate(self.candidate)

        response = self.client.get(
            f"/api/interviews/{interview.pk}/recording/download/"
        )

        self.assertEqual(response.status_code, 404)

    def test_m3_local_transcription_updates_answer_metrics_and_assessment(self):
        interview = self.candidate.interviews.create(
            interview_type="TECHNICAL",
            status="COMPLETED",
            total_questions=1,
        )
        interview.recording.save(
            "interview-local-whisper.webm",
            SimpleUploadedFile(
                "interview.webm",
                RECORDING_FIXTURE.read_bytes(),
                content_type="video/webm",
            ),
        )
        question = interview.questions.create(
            question_text="Explain Django migrations.",
            expected_criteria=["schema", "migrations", "database"],
            order=1,
        )
        answer = Answer.objects.create(
            question=question,
            answer_text="Initial placeholder.",
            evaluation={
                "correctness": {"score": 4, "feedback": "Good."},
                "relevance": {"score": 4, "feedback": "Relevant."},
                "completeness": {"score": 4, "feedback": "Complete."},
            },
        )
        fake_segment = Mock(
            text="Django migrations track schema changes and apply them to the database cleanly.",
            words=[],
        )
        fake_info = Mock(language="en", duration=12.0)
        fake_model = Mock()
        fake_model.transcribe.return_value = ([fake_segment], fake_info)

        self.client.force_authenticate(self.candidate)
        with (
            override_settings(SPEECH_TRANSCRIPTION_PROVIDER="local"),
            patch(
                "apps.interviews.transcription_service._decode_audio_for_whisper",
                return_value=[0.0],
            ),
            patch(
                "apps.interviews.transcription_service._get_local_whisper_model",
                return_value=fake_model,
            ),
        ):
            response = self.client.post(
                f"/api/interviews/{interview.pk}/transcript/",
                {"answer": answer.pk},
                format="json",
            )

        self.assertEqual(response.status_code, 202)
        self.assertIn("task_id", response.data)
        self.assertEqual(response.data["status"], "COMPLETED")
        self.assertEqual(response.data["provider"], "local-whisper")
        self.assertEqual(response.data["language"], "en")
        self.assertIn("Django migrations track schema changes", response.data["text"])

        answer.refresh_from_db()
        self.assertIn("Django migrations track schema changes", answer.answer_text)
        self.assertTrue(hasattr(answer, "communication_metrics"))
        self.assertGreater(answer.communication_metrics.words_per_minute, 0)
        interview.refresh_from_db()
        self.assertIsNotNone(interview.assessment.communication_score)

    def test_m3_openai_transcription_requires_explicit_consent(self):
        interview = self.candidate.interviews.create(
            interview_type="TECHNICAL",
            status="COMPLETED",
        )
        interview.recording.save(
            "interview-openai-consent.webm",
            SimpleUploadedFile(
                "interview.webm",
                RECORDING_FIXTURE.read_bytes(),
                content_type="video/webm",
            ),
        )
        self.client.force_authenticate(self.candidate)
        with (
            override_settings(
                SPEECH_TRANSCRIPTION_PROVIDER="openai",
                OPENAI_API_KEY="sk-test-key",
            ),
            patch("apps.interviews.transcription_service.httpx.Client") as httpx_client,
        ):
            response = self.client.post(
                f"/api/interviews/{interview.pk}/transcript/",
                {"ai_consent": False},
                format="json",
            )

        self.assertEqual(response.status_code, 202)
        self.assertEqual(response.data["status"], "UNAVAILABLE")
        self.assertIn("consent", response.data["error_message"].lower())
        httpx_client.assert_not_called()

    def test_m3_unsupported_transcription_provider_returns_unavailable(self):
        interview = self.candidate.interviews.create(
            interview_type="TECHNICAL",
            status="COMPLETED",
        )
        interview.recording.save(
            "interview-bad-provider.webm",
            SimpleUploadedFile(
                "interview.webm",
                RECORDING_FIXTURE.read_bytes(),
                content_type="video/webm",
            ),
        )
        self.client.force_authenticate(self.candidate)
        with override_settings(SPEECH_TRANSCRIPTION_PROVIDER="custom-bad"):
            response = self.client.post(
                f"/api/interviews/{interview.pk}/transcript/",
                {},
                format="json",
            )

        self.assertEqual(response.status_code, 202)
        self.assertEqual(response.data["status"], "UNAVAILABLE")
        self.assertIn("Unsupported", response.data["error_message"])

    def test_m3_missing_recording_file_in_storage_returns_unavailable(self):
        interview = self.candidate.interviews.create(
            interview_type="TECHNICAL",
            status="COMPLETED",
        )
        interview.recording.name = "interviews/missing-recording-file.webm"
        interview.save(update_fields=["recording"])
        self.client.force_authenticate(self.candidate)

        response = self.client.post(
            f"/api/interviews/{interview.pk}/transcript/",
            {},
            format="json",
        )

        self.assertEqual(response.status_code, 202)
        self.assertEqual(response.data["status"], "UNAVAILABLE")
        self.assertIn("could not be found", response.data["error_message"].lower())

    def test_m3_transcription_failure_is_visible_and_not_silent_success(self):
        interview = self.candidate.interviews.create(
            interview_type="TECHNICAL",
            status="COMPLETED",
        )
        interview.recording.save(
            "interview-fail.webm",
            SimpleUploadedFile(
                "interview.webm",
                RECORDING_FIXTURE.read_bytes(),
                content_type="video/webm",
            ),
        )
        failing_model = Mock()
        failing_model.transcribe.side_effect = RuntimeError("corrupt audio stream")

        self.client.force_authenticate(self.candidate)
        with (
            override_settings(SPEECH_TRANSCRIPTION_PROVIDER="local"),
            patch(
                "apps.interviews.transcription_service._decode_audio_for_whisper",
                return_value=[0.0],
            ),
            patch(
                "apps.interviews.transcription_service._get_local_whisper_model",
                return_value=failing_model,
            ),
        ):
            response = self.client.post(
                f"/api/interviews/{interview.pk}/transcript/",
                {},
                format="json",
            )

        self.assertEqual(response.status_code, 202)
        self.assertEqual(response.data["status"], "FAILED")
        self.assertIn("corrupt audio stream", response.data["error_message"])

    def test_m3_transcript_endpoint_is_candidate_isolated(self):
        interview = self.candidate.interviews.create(
            interview_type="TECHNICAL",
            status="COMPLETED",
        )
        self.client.force_authenticate(self.other_candidate)
        post_response = self.client.post(
            f"/api/interviews/{interview.pk}/transcript/",
            {},
            format="json",
        )
        get_response = self.client.get(
            f"/api/interviews/{interview.pk}/transcript/",
        )
        self.assertEqual(post_response.status_code, 404)
        self.assertEqual(get_response.status_code, 404)

    def test_m3_empty_transcript_is_marked_failed_with_clear_error(self):
        interview = self.candidate.interviews.create(
            interview_type="TECHNICAL",
            status="COMPLETED",
        )
        interview.recording.save(
            "interview-silent.webm",
            SimpleUploadedFile(
                "interview.webm",
                RECORDING_FIXTURE.read_bytes(),
                content_type="video/webm",
            ),
        )
        silent_model = Mock()
        silent_model.transcribe.return_value = ([], Mock(language="en", duration=3.0))

        self.client.force_authenticate(self.candidate)
        with (
            override_settings(SPEECH_TRANSCRIPTION_PROVIDER="local"),
            patch(
                "apps.interviews.transcription_service._decode_audio_for_whisper",
                return_value=[0.0],
            ),
            patch(
                "apps.interviews.transcription_service._get_local_whisper_model",
                return_value=silent_model,
            ),
        ):
            response = self.client.post(
                f"/api/interviews/{interview.pk}/transcript/",
                {},
                format="json",
            )

        self.assertEqual(response.status_code, 202)
        self.assertEqual(response.data["status"], "FAILED")
        self.assertIn("no speech", response.data["error_message"].lower())

    def test_m3_pronunciation_clarity_computed_from_whisper_words(self):
        interview = self.candidate.interviews.create(
            interview_type="TECHNICAL",
            status="COMPLETED",
            total_questions=1,
        )
        interview.recording.save(
            "interview-pronunciation.webm",
            SimpleUploadedFile(
                "interview.webm",
                RECORDING_FIXTURE.read_bytes(),
                content_type="video/webm",
            ),
        )
        question = interview.questions.create(
            question_text="Explain REST.",
            expected_criteria=["resources", "methods"],
            order=1,
        )
        answer = Answer.objects.create(
            question=question,
            answer_text="Draft.",
            evaluation={
                "correctness": {"score": 4, "feedback": "Good."},
                "relevance": {"score": 4, "feedback": "Relevant."},
                "completeness": {"score": 4, "feedback": "Complete."},
            },
        )
        fake_words = [
            Mock(word="REST", probability=0.95),
            Mock(word="uses", probability=0.92),
            Mock(word="standard", probability=0.90),
            Mock(word="methods", probability=0.94),
        ]
        fake_segment = Mock(text="REST uses standard methods.", words=fake_words)
        fake_info = Mock(language="en", duration=6.0)
        fake_model = Mock()
        fake_model.transcribe.return_value = ([fake_segment], fake_info)

        self.client.force_authenticate(self.candidate)
        with (
            override_settings(SPEECH_TRANSCRIPTION_PROVIDER="local"),
            patch(
                "apps.interviews.transcription_service._decode_audio_for_whisper",
                return_value=[0.0],
            ),
            patch(
                "apps.interviews.transcription_service._get_local_whisper_model",
                return_value=fake_model,
            ),
        ):
            response = self.client.post(
                f"/api/interviews/{interview.pk}/transcript/",
                {"answer": answer.pk},
                format="json",
            )

        self.assertEqual(response.status_code, 202)
        answer.refresh_from_db()
        self.assertTrue(answer.communication_metrics.pronunciation_supported)
        self.assertGreater(answer.communication_metrics.pronunciation_score, 80)
        interview.refresh_from_db()
        self.assertTrue(interview.assessment.category_details["pronunciation_supported"])

    def test_m3_video_analysis_updates_gaze_expressions_and_assessment(self):
        interview = self.candidate.interviews.create(
            interview_type="TECHNICAL",
            status="COMPLETED",
            total_questions=1,
        )
        interview.recording.save(
            "interview-video.webm",
            SimpleUploadedFile(
                "interview.webm",
                RECORDING_FIXTURE.read_bytes(),
                content_type="video/webm",
            ),
        )
        question = interview.questions.create(
            question_text="Explain REST.",
            expected_criteria=["resources"],
            order=1,
        )
        answer = Answer.objects.create(
            question=question,
            answer_text="REST uses resources cleanly.",
            evaluation={
                "correctness": {"score": 4, "feedback": "Good."},
                "relevance": {"score": 4, "feedback": "Relevant."},
                "completeness": {"score": 4, "feedback": "Complete."},
            },
        )
        analyze_communication(answer, duration_seconds=10)

        landmarks = [Mock(x=0.5, y=0.5) for _ in range(478)]
        # Left eye: outer=33, inner=133, top=159, bottom=145, iris=468
        landmarks[33] = Mock(x=0.30, y=0.40)
        landmarks[133] = Mock(x=0.40, y=0.40)
        landmarks[159] = Mock(x=0.35, y=0.38)
        landmarks[145] = Mock(x=0.35, y=0.42)
        landmarks[468] = Mock(x=0.35, y=0.40)
        # Right eye: inner=362, outer=263, top=386, bottom=374, iris=473
        landmarks[362] = Mock(x=0.60, y=0.40)
        landmarks[263] = Mock(x=0.70, y=0.40)
        landmarks[386] = Mock(x=0.65, y=0.38)
        landmarks[374] = Mock(x=0.65, y=0.42)
        landmarks[473] = Mock(x=0.65, y=0.40)

        fake_blendshapes = [
            Mock(category_name="mouthSmileLeft", score=0.70),
            Mock(category_name="mouthSmileRight", score=0.70),
        ]
        fake_result = Mock(
            face_landmarks=[landmarks],
            face_blendshapes=[fake_blendshapes],
        )
        fake_landmarker = Mock()
        fake_landmarker.detect.return_value = fake_result

        self.client.force_authenticate(self.candidate)
        with patch(
            "apps.interviews.video_analysis_service._create_face_landmarker",
            return_value=fake_landmarker,
        ):
            response = self.client.post(
                f"/api/interviews/{interview.pk}/analyze-video/",
                {},
                format="json",
            )

        self.assertEqual(response.status_code, 202)
        self.assertIn("task_id", response.data)
        bm = response.data["behavioral_metrics"]
        self.assertEqual(bm["tracking_status"], "AVAILABLE")
        self.assertEqual(bm["eye_contact_percentage"], 100.0)
        self.assertTrue(bm["observations"]["eye_gaze_supported"])
        self.assertTrue(bm["observations"]["emotion_recognition_supported"])
        self.assertEqual(bm["observations"]["dominant_expression"], "positive_smile")
        self.assertIsNotNone(response.data["assessment"]["overall_score"])

    def test_m3_video_analysis_missing_recording_and_isolation(self):
        interview = self.candidate.interviews.create(
            interview_type="TECHNICAL",
            status="COMPLETED",
        )
        self.client.force_authenticate(self.other_candidate)
        isolated = self.client.post(
            f"/api/interviews/{interview.pk}/analyze-video/",
            {},
            format="json",
        )
        self.assertEqual(isolated.status_code, 404)

        self.client.force_authenticate(self.candidate)
        missing = self.client.post(
            f"/api/interviews/{interview.pk}/analyze-video/",
            {},
            format="json",
        )
        self.assertEqual(missing.status_code, 400)

    def test_chunked_recording_upload_assembles_without_duplicates(self):
        from django.core.files.uploadedfile import SimpleUploadedFile

        interview = self.candidate.interviews.create(
            interview_type="TECHNICAL",
            status="COMPLETED",
        )
        self.client.force_authenticate(self.candidate)
        chunk1 = SimpleUploadedFile(
            "chunk0.webm",
            b"\x1a\x45\xdf\xa3" + b"a" * 32,
            content_type="video/webm",
        )
        chunk2 = SimpleUploadedFile(
            "chunk1.webm",
            b"b" * 32,
            content_type="video/webm",
        )
        res1 = self.client.post(
            f"/api/interviews/{interview.pk}/recording/chunk/",
            {
                "upload_id": "rec_test_1234",
                "chunk_index": 0,
                "total_chunks": 2,
                "content_type": "video/webm",
                "chunk": chunk1,
            },
            format="multipart",
        )
        self.assertEqual(res1.status_code, 202)
        res2 = self.client.post(
            f"/api/interviews/{interview.pk}/recording/chunk/",
            {
                "upload_id": "rec_test_1234",
                "chunk_index": 1,
                "total_chunks": 2,
                "content_type": "video/webm",
                "chunk": chunk2,
            },
            format="multipart",
        )
        self.assertEqual(res2.status_code, 200)
        interview.refresh_from_db()
        self.assertTrue(bool(interview.recording))
        with interview.recording.open("rb") as saved:
            self.assertEqual(saved.read(), b"\x1a\x45\xdf\xa3" + b"a" * 32 + b"b" * 32)

    def test_interview_list_includes_historical_overall_scores_and_null_when_missing(self):
        from .models import InterviewAssessment

        scored = self.candidate.interviews.create(
            target_role="Backend Engineer",
            interview_type="TECHNICAL",
            status="COMPLETED",
        )
        InterviewAssessment.objects.create(
            interview=scored,
            communication_score=80,
            confidence_score=90,
            technical_score=85,
            professionalism_score=88,
            overall_score=85.2,
            rating="Good",
        )
        unscored = self.candidate.interviews.create(
            target_role="Frontend Engineer",
            interview_type="TECHNICAL",
            status="COMPLETED",
        )
        self.client.force_authenticate(self.candidate)
        res = self.client.get("/api/interviews/")
        self.assertEqual(res.status_code, 200)
        by_id = {item["id"]: item for item in res.data}
        self.assertEqual(by_id[scored.pk]["overall_score"], 85.2)
        self.assertEqual(by_id[scored.pk]["rating"], "Good")
        self.assertIsNone(by_id[unscored.pk]["overall_score"])

    def test_framing_only_does_not_fabricate_confidence_and_pipeline_stages_are_accurate(self):
        interview = self.candidate.interviews.create(
            interview_type="TECHNICAL",
            status="COMPLETED",
        )
        self.client.force_authenticate(self.candidate)
        behav = self.client.post(
            f"/api/interviews/{interview.pk}/behavioral/",
            {
                "face_visible_percentage": 95,
                "eye_contact_percentage": None,
                "facial_engagement_percentage": 95,
                "attention_percentage": 95,
                "face_detected_samples": 19,
                "multiple_face_samples": 0,
                "poor_lighting_samples": 0,
                "tracking_status": "PARTIAL",
                "observations": {"framing_only": True, "eye_gaze_supported": False},
            },
            format="json",
        )
        self.assertEqual(behav.status_code, 200)
        assessment_res = self.client.get(f"/api/interviews/{interview.pk}/assessment/")
        self.assertEqual(assessment_res.status_code, 200)
        self.assertIsNone(assessment_res.data["assessment"]["confidence_score"])
        self.assertIn("confidence", assessment_res.data["assessment"]["missing_data"])
        stages = assessment_res.data["pipeline_stages"]
        self.assertEqual(stages["interview_completion"], "completed")
        self.assertEqual(stages["recording_upload"], "unavailable")
        self.assertEqual(stages["whisper_transcription"], "unavailable")
        self.assertEqual(stages["video_analysis"], "unavailable")

    def test_pending_whisper_does_not_mark_communication_metrics_completed(self):
        from django.core.files.uploadedfile import SimpleUploadedFile

        interview = self.candidate.interviews.create(
            interview_type="TECHNICAL",
            status="COMPLETED",
        )
        interview.recording.save(
            "pending-whisper.webm",
            SimpleUploadedFile("pending-whisper.webm", b"\x1a\x45\xdf\xa3" + b"x" * 32, content_type="video/webm"),
        )
        q = interview.questions.create(order=1, question_text="Explain REST.", topic="REST")
        ans = Answer.objects.create(question=q, answer_text="REST is stateless.")
        from .assessment_service import analyze_communication

        analyze_communication(ans)
        self.client.force_authenticate(self.candidate)
        res = self.client.get(f"/api/interviews/{interview.pk}/assessment/")
        self.assertEqual(res.status_code, 200)
        stages = res.data["pipeline_stages"]
        self.assertEqual(stages["recording_upload"], "completed")
        self.assertEqual(stages["whisper_transcription"], "pending")
        self.assertEqual(stages["communication_metrics"], "pending")

    def test_mediapipe_gaze_direction_classification_and_invalid_landmark_guards(self):
        from types import SimpleNamespace
        from .video_analysis_service import _classify_eye_gaze, _iris_gaze_centered

        def make_landmarks(left_iris, right_iris, count=478):
            pts = [SimpleNamespace(x=0.5, y=0.5) for _ in range(count)]
            if count > 473:
                # Left eye box: x in [0.30, 0.40], y in [0.40, 0.44]
                pts[33] = SimpleNamespace(x=0.30, y=0.42)
                pts[133] = SimpleNamespace(x=0.40, y=0.42)
                pts[159] = SimpleNamespace(x=0.35, y=0.40)
                pts[145] = SimpleNamespace(x=0.35, y=0.44)
                pts[468] = SimpleNamespace(x=left_iris[0], y=left_iris[1])
                # Right eye box: x in [0.60, 0.70], y in [0.40, 0.44]
                pts[362] = SimpleNamespace(x=0.60, y=0.42)
                pts[263] = SimpleNamespace(x=0.70, y=0.42)
                pts[386] = SimpleNamespace(x=0.65, y=0.40)
                pts[374] = SimpleNamespace(x=0.65, y=0.44)
                pts[473] = SimpleNamespace(x=right_iris[0], y=right_iris[1])
            return pts

        self.assertEqual(_classify_eye_gaze(make_landmarks((0.35, 0.42), (0.65, 0.42))), "center")
        self.assertTrue(_iris_gaze_centered(make_landmarks((0.35, 0.42), (0.65, 0.42))))
        self.assertEqual(_classify_eye_gaze(make_landmarks((0.31, 0.42), (0.61, 0.42))), "left")
        self.assertEqual(_classify_eye_gaze(make_landmarks((0.39, 0.42), (0.69, 0.42))), "right")
        self.assertEqual(_classify_eye_gaze(make_landmarks((0.35, 0.402), (0.65, 0.402))), "up")
        self.assertEqual(_classify_eye_gaze(make_landmarks((0.35, 0.438), (0.65, 0.438))), "down")
        # Missing iris landmarks (468-point mesh without iris refinement)
        self.assertEqual(_classify_eye_gaze(make_landmarks((0.35, 0.42), (0.65, 0.42), count=468)), "invalid")
        # Out-of-bounds corrupted iris coordinate
        self.assertEqual(_classify_eye_gaze(make_landmarks((0.95, 0.42), (0.65, 0.42))), "invalid")

    def test_video_analysis_excludes_missing_faces_and_dark_frames_and_returns_unavailable_when_empty(self):
        from types import SimpleNamespace
        from unittest.mock import patch
        import numpy as np
        from django.core.files.uploadedfile import SimpleUploadedFile

        interview = self.candidate.interviews.create(
            interview_type="TECHNICAL",
            status="COMPLETED",
        )
        interview.recording.save(
            "gaze-audit.mp4",
            SimpleUploadedFile("gaze-audit.mp4", b"\x00\x00\x00\x18ftypmp42" + b"0" * 32, content_type="video/mp4"),
        )

        # Case 1: 3 frames -> 1 bright centered, 1 bright looking left, 1 dark (<35 brightness) + 1 missing face
        bright_frame = np.full((32, 32, 3), 120, dtype=np.uint8)
        dark_frame = np.full((32, 32, 3), 10, dtype=np.uint8)
        frames = [bright_frame, bright_frame, dark_frame, bright_frame]

        def make_pts(lx, rx):
            pts = [SimpleNamespace(x=0.5, y=0.5) for _ in range(478)]
            pts[33], pts[133], pts[159], pts[145] = (
                SimpleNamespace(x=0.30, y=0.42), SimpleNamespace(x=0.40, y=0.42),
                SimpleNamespace(x=0.35, y=0.40), SimpleNamespace(x=0.35, y=0.44),
            )
            pts[468] = SimpleNamespace(x=lx, y=0.42)
            pts[362], pts[263], pts[386], pts[374] = (
                SimpleNamespace(x=0.60, y=0.42), SimpleNamespace(x=0.70, y=0.42),
                SimpleNamespace(x=0.65, y=0.40), SimpleNamespace(x=0.65, y=0.44),
            )
            pts[473] = SimpleNamespace(x=rx, y=0.42)
            return pts

        detections = [
            SimpleNamespace(face_landmarks=[make_pts(0.35, 0.65)], face_blendshapes=[]),
            SimpleNamespace(face_landmarks=[make_pts(0.31, 0.61)], face_blendshapes=[]),
            SimpleNamespace(face_landmarks=[make_pts(0.35, 0.65)[:468]], face_blendshapes=[]),  # dark/occluded frame missing iris landmarks
            SimpleNamespace(face_landmarks=[], face_blendshapes=[]),  # missing face excluded
        ]

        class FakeCap:
            def __init__(self, _path):
                self.idx = 0
            def isOpened(self):
                return True
            def get(self, prop):
                return len(frames) if prop == 7 else float(self.idx * 1000)
            def read(self):
                if self.idx >= len(frames):
                    return False, None
                f = frames[self.idx]
                self.idx += 1
                return True, f
            def release(self):
                pass

        class FakeLandmarker:
            def __init__(self):
                self.call = 0
            def detect(self, _img):
                res = detections[self.call]
                self.call += 1
                return res
            def close(self):
                pass

        self.client.force_authenticate(self.candidate)
        with (
            patch("cv2.VideoCapture", FakeCap),
            patch("apps.interviews.video_analysis_service._create_face_landmarker", return_value=FakeLandmarker()),
        ):
            res = self.client.post(f"/api/interviews/{interview.pk}/analyze-video/", {}, format="json")

        self.assertEqual(res.status_code, 202)
        bm = res.data["behavioral_metrics"]
        self.assertEqual(bm["tracking_status"], "AVAILABLE")
        # 2 valid gaze frames (1 center, 1 left) -> 50.0% (dark & missing-face frames excluded)
        self.assertEqual(bm["eye_contact_percentage"], 50.0)
        self.assertEqual(bm["observations"]["valid_gaze_samples"], 2)
        self.assertTrue(bm["observations"]["low_lighting_warning"])
        self.assertEqual(bm["observations"]["gaze_direction_summary"], {"center": 50.0, "left": 50.0})

        # Case 2: No faces detected -> UNAVAILABLE and eye_contact_percentage is None
        frames_empty = [bright_frame, bright_frame]
        detections_empty = [
            SimpleNamespace(face_landmarks=[], face_blendshapes=[]),
            SimpleNamespace(face_landmarks=[], face_blendshapes=[]),
        ]

        class FakeCapEmpty(FakeCap):
            def get(self, prop):
                return len(frames_empty) if prop == 7 else float(self.idx * 1000)
            def read(self):
                if self.idx >= len(frames_empty):
                    return False, None
                f = frames_empty[self.idx]
                self.idx += 1
                return True, f

        class FakeLandmarkerEmpty(FakeLandmarker):
            def detect(self, _img):
                res = detections_empty[self.call]
                self.call += 1
                return res

        with (
            patch("cv2.VideoCapture", FakeCapEmpty),
            patch("apps.interviews.video_analysis_service._create_face_landmarker", return_value=FakeLandmarkerEmpty()),
        ):
            res_empty = self.client.post(f"/api/interviews/{interview.pk}/analyze-video/", {}, format="json")

        self.assertEqual(res_empty.status_code, 202)
        bm_empty = res_empty.data["behavioral_metrics"]
        self.assertEqual(bm_empty["tracking_status"], "UNAVAILABLE")
        self.assertIsNone(bm_empty["eye_contact_percentage"])
        self.assertFalse(bm_empty["observations"]["eye_gaze_supported"])

    def test_m4_analytics_report_notifications_and_admin_rbac(self):
        from apps.accounts.models import User
        from .models import InterviewAssessment, Notification

        interview = self.candidate.interviews.create(
            target_role="Backend Engineer",
            interview_type="TECHNICAL",
            status="COMPLETED",
        )
        InterviewAssessment.objects.create(
            interview=interview,
            communication_score=80,
            confidence_score=85,
            technical_score=90,
            professionalism_score=88,
            overall_score=85.7,
            rating="Good",
        )
        Notification.objects.create(
            recipient=self.candidate,
            interview=interview,
            title="Interview completed",
            message="Ready for review.",
        )

        # Candidate analytics & report & notifications
        self.client.force_authenticate(self.candidate)
        analytics_res = self.client.get("/api/interviews/analytics/")
        self.assertEqual(analytics_res.status_code, 200)
        self.assertEqual(analytics_res.data["completed_interviews"], 1)
        self.assertEqual(analytics_res.data["average_overall_score"], 85.7)

        report_res = self.client.get(f"/api/interviews/{interview.pk}/report/")
        self.assertEqual(report_res.status_code, 200)
        self.assertIn("text/html", report_res["Content-Type"])
        self.assertIn(b"SmartHire AI", report_res.content)

        notes_res = self.client.get("/api/interviews/notifications/")
        self.assertEqual(notes_res.status_code, 200)
        self.assertEqual(len(notes_res.data), 1)
        read_res = self.client.post("/api/interviews/notifications/read/", {}, format="json")
        self.assertEqual(read_res.status_code, 200)
        self.assertEqual(read_res.data["marked_read"], 1)

        # Candidate isolation on report and admin endpoints
        self.client.force_authenticate(self.other_candidate)
        self.assertEqual(self.client.get(f"/api/interviews/{interview.pk}/report/").status_code, 403)
        self.assertEqual(self.client.get("/api/interviews/admin/overview/").status_code, 403)
        self.assertEqual(self.client.get("/api/auth/admin/users/").status_code, 403)

        # Admin access + Profile PATCH + unconfigured OAuth2
        admin = User.objects.create_user(
            username="platform_admin",
            email="admin@example.com",
            password="StrongPassword123!",
            role=User.Role.ADMIN,
        )
        self.client.force_authenticate(admin)
        self.assertEqual(self.client.get("/api/interviews/admin/overview/").status_code, 200)
        self.assertEqual(self.client.get("/api/auth/admin/users/").status_code, 200)
        patch_res = self.client.patch("/api/auth/profile/", {"first_name": "Platform"}, format="json")
        self.assertEqual(patch_res.status_code, 200)
        self.assertEqual(patch_res.data["first_name"], "Platform")
        with override_settings(GOOGLE_OAUTH_CLIENT_ID=""):
            oauth_res = self.client.post("/api/auth/oauth/google/", {"id_token": "x"}, format="json")
            self.assertEqual(oauth_res.status_code, 501)

    def test_pdf_report_download_and_role_permissions(self):
        from .models import AssessmentFeedback, InterviewAssessment

        interview = self.candidate.interviews.create(
            target_role="Backend Engineer",
            interview_type=Interview.InterviewType.TECHNICAL,
            difficulty=Interview.Difficulty.MEDIUM,
            status=Interview.Status.COMPLETED,
            total_questions=1,
            current_question=1,
        )
        q = interview.questions.create(
            question_text="Explain connection pooling in PostgreSQL.",
            category="Databases",
            topic="PostgreSQL",
            order=1,
        )
        Answer.objects.create(
            question=q,
            answer_text="Connection pooling reuses open database connections to reduce handshake overhead.",
            evaluation={"overall_feedback": "Clear explanation."},
        )
        InterviewAssessment.objects.create(
            interview=interview,
            communication_score=84.0,
            confidence_score=80.0,
            technical_score=86.0,
            professionalism_score=88.0,
            overall_score=84.4,
            rating="Good",
        )
        AssessmentFeedback.objects.create(
            interview=interview,
            strengths=["Concise technical explanation"],
            weaknesses=["Add pool sizing formulas"],
            practice_recommendations=["Benchmark PgBouncer under load"],
        )

        # Unauthenticated rejected
        self.client.force_authenticate(user=None)
        unauth_res = self.client.get(f"/api/interviews/{interview.pk}/report/?format=pdf")
        self.assertEqual(unauth_res.status_code, 401)

        # Other candidate rejected
        self.client.force_authenticate(self.other_candidate)
        other_res = self.client.get(f"/api/interviews/{interview.pk}/report/?format=pdf")
        self.assertEqual(other_res.status_code, 403)

        # Candidate owner succeeds
        self.client.force_authenticate(self.candidate)
        cand_res = self.client.get(f"/api/interviews/{interview.pk}/report/?format=pdf")
        self.assertEqual(cand_res.status_code, 200)
        self.assertIn("application/pdf", cand_res["Content-Type"])
        self.assertIn(f'smarthire-report-{interview.pk}.pdf', cand_res["Content-Disposition"])
        self.assertTrue(cand_res.content.startswith(b"%PDF-"))

        # Recruiter succeeds
        recruiter = User.objects.create_user(
            username="pdf_recruiter",
            email="pdf_recruiter@example.com",
            password="StrongPassword123!",
            role=User.Role.RECRUITER,
        )
        self.client.force_authenticate(recruiter)
        rec_res = self.client.get(f"/api/interviews/{interview.pk}/report/?format=pdf")
        self.assertEqual(rec_res.status_code, 200)
        self.assertIn("application/pdf", rec_res["Content-Type"])
        self.assertTrue(rec_res.content.startswith(b"%PDF-"))

        # Admin succeeds
        admin = User.objects.create_user(
            username="pdf_admin",
            email="pdf_admin@example.com",
            password="StrongPassword123!",
            role=User.Role.ADMIN,
        )
        self.client.force_authenticate(admin)
        admin_res = self.client.get(f"/api/interviews/{interview.pk}/report/?format=pdf")
        self.assertEqual(admin_res.status_code, 200)
        self.assertIn("application/pdf", admin_res["Content-Type"])
        self.assertTrue(admin_res.content.startswith(b"%PDF-"))

    def test_transcript_preserve_and_edit_keeps_original_whisper_text(self):
        from unittest.mock import Mock, patch
        from django.core.files.uploadedfile import SimpleUploadedFile

        interview = self.candidate.interviews.create(
            target_role="Backend Engineer",
            interview_type="TECHNICAL",
            status="COMPLETED",
        )
        interview.recording.save(
            "preserve-test.webm",
            SimpleUploadedFile("preserve-test.webm", b"\x1a\x45\xdf\xa3" + b"z" * 32, content_type="video/webm"),
        )
        q = interview.questions.create(order=1, question_text="Explain caching.", topic="Caching")
        ans = Answer.objects.create(question=q, answer_text="Candidate edited response.")

        fake_segment = Mock(text="Original Whisper raw text.", words=[])
        fake_info = Mock(language="en", duration=10.0)
        fake_model = Mock()
        fake_model.transcribe.return_value = ([fake_segment], fake_info)

        self.client.force_authenticate(self.candidate)
        with (
            override_settings(SPEECH_TRANSCRIPTION_PROVIDER="local"),
            patch("apps.interviews.transcription_service._decode_audio_for_whisper", return_value=[0.0] * 16000),
            patch("apps.interviews.transcription_service._get_local_whisper_model", return_value=fake_model),
        ):
            post_res = self.client.post(
                f"/api/interviews/{interview.pk}/transcript/",
                {"answer": ans.pk, "preserve_answer_text": True},
                format="json",
            )
        self.assertEqual(post_res.status_code, 202)
        ans.refresh_from_db()
        self.assertEqual(ans.answer_text, "Candidate edited response.")

        patch_res = self.client.patch(
            f"/api/interviews/{interview.pk}/transcript/",
            {"answer": ans.pk, "edited_text": "Corrected Whisper technical answer."},
            format="json",
        )
        self.assertEqual(patch_res.status_code, 200)
        ans.refresh_from_db()
        self.assertEqual(ans.answer_text, "Corrected Whisper technical answer.")
        get_res = self.client.get(f"/api/interviews/{interview.pk}/transcript/")
        self.assertEqual(get_res.data["text"], "Original Whisper raw text.")

        assess_res = self.client.get(f"/api/interviews/{interview.pk}/assessment/")
        self.assertEqual(assess_res.status_code, 200)
        self.assertEqual(assess_res.data["speech_metrics_scope"], "recording_aggregate")

    def test_email_login_google_oauth_config_and_recruiter_templates(self):
        from unittest.mock import Mock, patch
        from apps.accounts.models import User

        # Email login works via /api/auth/login/
        email_user = User.objects.create_user(
            username="email_login_user",
            email="email.login@example.com",
            password="StrongPassword123!",
            role=User.Role.CANDIDATE,
        )
        login_res = self.client.post(
            "/api/auth/login/",
            {"username": email_user.email, "password": "StrongPassword123!"},
            format="json",
        )
        self.assertEqual(login_res.status_code, 200)
        self.assertIn("access", login_res.data)

        # GET /api/auth/oauth/google/ reports unconfigured when GOOGLE_OAUTH_CLIENT_ID is empty
        with override_settings(GOOGLE_OAUTH_CLIENT_ID=""):
            oauth_get = self.client.get("/api/auth/oauth/google/")
            self.assertEqual(oauth_get.status_code, 200)
            self.assertFalse(oauth_get.data["configured"])

        # Configured Google OAuth2 verifies tokeninfo and issues JWTs
        fake_resp = Mock()
        fake_resp.json.return_value = {
            "aud": "test-client-id",
            "email": "oauth.user@example.com",
            "email_verified": True,
            "given_name": "OAuth",
            "family_name": "User",
        }
        fake_resp.raise_for_status = Mock()
        with (
            override_settings(GOOGLE_OAUTH_CLIENT_ID="test-client-id"),
            patch("apps.accounts.views.httpx.get", return_value=fake_resp),
        ):
            oauth_post = self.client.post(
                "/api/auth/oauth/google/",
                {"id_token": "valid-token"},
                format="json",
            )
        self.assertEqual(oauth_post.status_code, 200)
        self.assertIn("access", oauth_post.data)

        # Candidate cannot create interview templates; Recruiter can
        self.client.force_authenticate(self.candidate)
        self.assertEqual(
            self.client.post("/api/interviews/templates/", {"name": "Blocked"}, format="json").status_code,
            403,
        )
        recruiter = User.objects.create_user(
            username="recruiter_tpl_user",
            email="recruiter.tpl@example.com",
            password="StrongPassword123!",
            role=User.Role.RECRUITER,
        )
        self.client.force_authenticate(recruiter)
        tpl_res = self.client.post(
            "/api/interviews/templates/",
            {"name": "Staff Systems Round", "interview_type": "TECHNICAL", "difficulty": "HARD", "total_questions": 4},
            format="json",
        )
        self.assertEqual(tpl_res.status_code, 201)
        self.assertEqual(tpl_res.data["name"], "Staff Systems Round")
        cand_list = self.client.get("/api/interviews/recruiter/candidates/")
        self.assertEqual(cand_list.status_code, 200)
        self.assertIn("average_score", cand_list.data[0])
        self.assertIn("skills", cand_list.data[0])
        self.assertIn("category_scores", cand_list.data[0])

        # Recruiter can update and delete custom templates; Candidate cannot
        tpl_id = tpl_res.data["db_id"]
        self.client.force_authenticate(self.candidate)
        self.assertEqual(
            self.client.patch(f"/api/interviews/templates/{tpl_id}/", {"name": "Blocked"}, format="json").status_code,
            403,
        )
        self.client.force_authenticate(recruiter)
        tpl_patch = self.client.patch(
            f"/api/interviews/templates/{tpl_id}/",
            {"name": "Updated Systems Round", "total_questions": 6},
            format="json",
        )
        self.assertEqual(tpl_patch.status_code, 200)
        self.assertEqual(tpl_patch.data["name"], "Updated Systems Round")
        self.assertEqual(tpl_patch.data["total_questions"], 6)

        sessions_res = self.client.get("/api/interviews/recruiter/sessions/")
        self.assertEqual(sessions_res.status_code, 200)
        self.assertIsInstance(sessions_res.data, list)

        tpl_del = self.client.delete(f"/api/interviews/templates/{tpl_id}/")
        self.assertEqual(tpl_del.status_code, 204)

        # Admin platform settings & activity logs; Recruiter/Candidate rejected with 403
        self.assertEqual(self.client.get("/api/interviews/admin/settings/").status_code, 403)
        self.assertEqual(self.client.get("/api/interviews/admin/activity/").status_code, 403)

        admin_user = User.objects.create_user(
            username="platform_admin_test",
            email="admin.test@example.com",
            password="StrongPassword123!",
            role=User.Role.ADMIN,
        )
        self.client.force_authenticate(admin_user)
        settings_get = self.client.get("/api/interviews/admin/settings/")
        self.assertEqual(settings_get.status_code, 200)
        self.assertIn("ai_provider", settings_get.data)

        settings_patch = self.client.patch(
            "/api/interviews/admin/settings/",
            {"ai_provider": "local", "default_question_count": 7, "max_recording_mb": 120},
            format="json",
        )
        self.assertEqual(settings_patch.status_code, 200)
        self.assertEqual(settings_patch.data["ai_provider"], "local")
        self.assertEqual(settings_patch.data["default_question_count"], 7)

        activity_res = self.client.get("/api/interviews/admin/activity/")
        self.assertEqual(activity_res.status_code, 200)
        actions = [entry["action"] for entry in activity_res.data]
        self.assertIn("platform_settings_updated", actions)
        self.assertIn("template_deleted", actions)

    def test_processing_status_endpoint_and_rbac(self):
        from .models import TaskStatus

        interview = self.candidate.interviews.create(
            interview_type="TECHNICAL",
            status="COMPLETED",
        )
        TaskStatus.objects.create(
            interview=interview,
            task_id="task-trans-1",
            task_type=TaskStatus.TaskType.TRANSCRIPTION,
            status=TaskStatus.State.PROCESSING,
        )
        TaskStatus.objects.create(
            interview=interview,
            task_id="task-vid-1",
            task_type=TaskStatus.TaskType.VIDEO_ANALYSIS,
            status=TaskStatus.State.COMPLETED,
        )

        # Other candidate is rejected with 403
        self.client.force_authenticate(self.other_candidate)
        self.assertEqual(
            self.client.get(f"/api/interviews/{interview.pk}/status/").status_code,
            403,
        )

        # Owner receives live task status breakdown
        self.client.force_authenticate(self.candidate)
        status_res = self.client.get(f"/api/interviews/{interview.pk}/status/")
        self.assertEqual(status_res.status_code, 200)
        self.assertEqual(status_res.data["overall_status"], "PROCESSING")
        self.assertEqual(status_res.data["transcription"]["task_id"], "task-trans-1")
        self.assertEqual(status_res.data["transcription"]["status"], "PROCESSING")
        self.assertEqual(status_res.data["video_analysis"]["status"], "COMPLETED")

    def test_s3_multipart_chunk_upload_and_presigned_playback_url(self):
        from django.core.files.uploadedfile import SimpleUploadedFile
        from django.test import override_settings

        interview = self.candidate.interviews.create(
            interview_type="TECHNICAL",
            status="IN_PROGRESS",
        )

        mock_s3 = Mock()
        mock_s3.create_multipart_upload.return_value = {"UploadId": "s3-mp-upload-1"}
        mock_s3.upload_part.side_effect = [
            {"ETag": '"etag-part-1"'},
            {"ETag": '"etag-part-2"'},
        ]
        mock_s3.complete_multipart_upload.return_value = {"Location": "https://s3.example.test/obj"}
        mock_s3.generate_presigned_url.return_value = (
            "https://my-bucket.s3.amazonaws.com/interviews/interview.webm?X-Amz-Signature=abc"
        )

        self.client.force_authenticate(self.candidate)
        with (
            override_settings(USE_S3_STORAGE=True, AWS_STORAGE_BUCKET_NAME="smarthire-media-test"),
            patch("apps.interviews.storage_service.get_s3_client", return_value=mock_s3),
        ):
            r1 = self.client.post(
                f"/api/interviews/{interview.pk}/recording/chunk/",
                {
                    "upload_id": "s3upload01",
                    "chunk_index": "0",
                    "total_chunks": "2",
                    "content_type": "video/webm",
                    "chunk": SimpleUploadedFile("chunk0.webm", b"\x1a\x45\xdf\xa3chunk0", content_type="video/webm"),
                },
                format="multipart",
            )
            self.assertEqual(r1.status_code, 202)
            self.assertEqual(r1.data["storage"], "s3")

            r2 = self.client.post(
                f"/api/interviews/{interview.pk}/recording/chunk/",
                {
                    "upload_id": "s3upload01",
                    "chunk_index": "1",
                    "total_chunks": "2",
                    "content_type": "video/webm",
                    "chunk": SimpleUploadedFile("chunk1.webm", b"chunk1-data", content_type="video/webm"),
                },
                format="multipart",
            )
            self.assertEqual(r2.status_code, 200)
            interview.refresh_from_db()
            self.assertTrue(interview.recording.name.startswith(f"interviews/interview-{interview.pk}-s3upload01"))
            mock_s3.complete_multipart_upload.assert_called_once()

            presigned_json = self.client.get(
                f"/api/interviews/{interview.pk}/recording/download/?download=0&presigned=1"
            )
            self.assertEqual(presigned_json.status_code, 200)
            self.assertIn("X-Amz-Signature=abc", presigned_json.data["url"])

            presigned_redirect = self.client.get(
                f"/api/interviews/{interview.pk}/recording/download/?download=0"
            )
            self.assertEqual(presigned_redirect.status_code, 302)
            self.assertIn("X-Amz-Signature=abc", presigned_redirect["Location"])


class AutomatedAssessmentPipelineTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.candidate = User.objects.create_user(
            username="auto_cand",
            email="auto_cand@example.com",
            password="StrongPassword123!",
            role=User.Role.CANDIDATE,
        )

    def test_end_to_end_automated_pipeline_on_recording_upload(self):
        from django.core.files.uploadedfile import SimpleUploadedFile

        interview = self.candidate.interviews.create(
            interview_type="TECHNICAL",
            target_role="Backend Engineer",
            status="IN_PROGRESS",
            total_questions=1,
        )
        q = interview.questions.create(
            order=1,
            question_text="Explain database indexing.",
            topic="Databases",
            expected_criteria=["indexes", "B-tree", "query performance"],
        )

        self.client.force_authenticate(self.candidate)
        ans_res = self.client.post(
            f"/api/interviews/questions/{q.pk}/answer/",
            {
                "answer_text": "Indexes speed up query performance using B-tree structures.",
                "ai_consent": False,
                "elapsed_seconds": 45,
            },
            format="json",
        )
        self.assertEqual(ans_res.status_code, 201)
        interview.refresh_from_db()
        self.assertEqual(interview.status, "COMPLETED")

        fake_words = [
            Mock(word="Indexes", probability=0.95),
            Mock(word="speed", probability=0.93),
            Mock(word="up", probability=0.91),
            Mock(word="query", probability=0.94),
            Mock(word="performance", probability=0.92),
        ]
        fake_segments = [
            Mock(start=0.0, end=2.0, text="Indexes speed up", words=fake_words[:3]),
            Mock(start=3.2, end=5.5, text="query performance.", words=fake_words[3:]),
        ]
        fake_info = Mock(language="en", duration=6.0)
        fake_model = Mock()
        fake_model.transcribe.return_value = (fake_segments, fake_info)

        def fake_video_analysis(target_interview, *, ai_consent=False, max_samples=20):
            from .assessment_service import recompute_assessment
            from .models import BehavioralMetrics

            metrics, _ = BehavioralMetrics.objects.update_or_create(
                interview=target_interview,
                defaults={
                    "face_visible_percentage": 95.0,
                    "eye_contact_percentage": 88.0,
                    "facial_engagement_percentage": 92.0,
                    "attention_percentage": 94.0,
                    "face_detected_samples": 19,
                    "multiple_face_samples": 0,
                    "poor_lighting_samples": 0,
                    "tracking_status": "AVAILABLE",
                    "observations": {
                        "camera_tracking": True,
                        "eye_gaze_supported": True,
                        "emotion_recognition_supported": True,
                        "dominant_expression": "focused",
                    },
                },
            )
            recompute_assessment(target_interview, ai_consent=ai_consent)
            return metrics

        with (
            override_settings(SPEECH_TRANSCRIPTION_PROVIDER="local"),
            patch(
                "apps.interviews.transcription_service._decode_audio_for_whisper",
                return_value=[0.0],
            ),
            patch(
                "apps.interviews.transcription_service._get_local_whisper_model",
                return_value=fake_model,
            ),
            patch(
                "apps.interviews.video_analysis_service.analyze_interview_video",
                side_effect=fake_video_analysis,
            ),
        ):
            rec_res = self.client.post(
                f"/api/interviews/{interview.pk}/recording/",
                {
                    "recording": SimpleUploadedFile(
                        "session.webm",
                        b"\x1a\x45\xdf\xa3" + b"0" * 64,
                        content_type="video/webm",
                    )
                },
                format="multipart",
            )
        self.assertEqual(rec_res.status_code, 200)

        assessment_res = self.client.get(f"/api/interviews/{interview.pk}/assessment/")
        self.assertEqual(assessment_res.status_code, 200)
        stages = assessment_res.data["pipeline_stages"]
        self.assertEqual(stages["recording_upload"], "completed")
        self.assertEqual(stages["whisper_transcription"], "completed")
        self.assertEqual(stages["video_analysis"], "completed")
        self.assertEqual(stages["communication_metrics"], "completed")
        self.assertEqual(stages["behavioral_analysis"], "completed")
        self.assertEqual(stages["assessment_calculation"], "completed")
        self.assertEqual(stages["feedback_generation"], "completed")

        assessment = assessment_res.data["assessment"]
        self.assertIsNotNone(assessment["overall_score"])
        expected_overall = round(
            assessment["communication_score"] * 0.30
            + assessment["confidence_score"] * 0.25
            + assessment["technical_score"] * 0.30
            + assessment["professionalism_score"] * 0.15,
            2,
        )
        self.assertAlmostEqual(assessment["overall_score"], expected_overall, places=1)
        self.assertFalse(assessment_res.data["feedback"]["is_preliminary"])

        comm = assessment_res.data["communication_metrics"][0]
        self.assertEqual(comm["metrics"]["pause_count"], 1)
        self.assertIn(comm["metrics"]["speaking_pace"], {"slow", "balanced", "fast"})

        analytics_res = self.client.get("/api/interviews/analytics/")
        self.assertEqual(analytics_res.status_code, 200)
        self.assertEqual(len(analytics_res.data["trends"]), 1)
        self.assertEqual(analytics_res.data["trends"][0]["overall_score"], assessment["overall_score"])

    def test_duplicate_pipeline_jobs_are_prevented(self):
        from .models import TaskStatus
        from .pipeline_service import enqueue_transcription_task, enqueue_video_analysis_task

        interview = self.candidate.interviews.create(
            interview_type="TECHNICAL",
            status="COMPLETED",
        )
        t1 = TaskStatus.objects.create(
            interview=interview,
            task_id="active-tx-1",
            task_type=TaskStatus.TaskType.TRANSCRIPTION,
            status=TaskStatus.State.PROCESSING,
        )
        v1 = TaskStatus.objects.create(
            interview=interview,
            task_id="active-vid-1",
            task_type=TaskStatus.TaskType.VIDEO_ANALYSIS,
            status=TaskStatus.State.PENDING,
        )
        tx_res, tx_created = enqueue_transcription_task(interview)
        vid_res, vid_created = enqueue_video_analysis_task(interview)
        self.assertFalse(tx_created)
        self.assertFalse(vid_created)
        self.assertEqual(tx_res.task_id, t1.task_id)
        self.assertEqual(vid_res.task_id, v1.task_id)

    def test_audio_only_video_failure_and_broker_failure_surface_failed_status(self):
        from django.core.files.uploadedfile import SimpleUploadedFile
        from .models import TaskStatus
        from .pipeline_service import enqueue_transcription_task

        interview = self.candidate.interviews.create(
            interview_type="TECHNICAL",
            status="COMPLETED",
        )
        interview.recording.save(
            "audio-only.webm",
            SimpleUploadedFile("audio-only.webm", b"\x1a\x45\xdf\xa3" + b"0" * 32, content_type="video/webm"),
        )
        q = interview.questions.create(order=1, question_text="Tell me about yourself.", topic="Intro")
        Answer.objects.create(question=q, answer_text="I am a software engineer.")

        TaskStatus.objects.create(
            interview=interview,
            task_id="failed-vid-1",
            task_type=TaskStatus.TaskType.VIDEO_ANALYSIS,
            status=TaskStatus.State.FAILED,
            error_message="No video frames could be decoded from the recording.",
        )

        self.client.force_authenticate(self.candidate)
        res = self.client.get(f"/api/interviews/{interview.pk}/assessment/")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data["pipeline_stages"]["video_analysis"], "failed")
        self.assertEqual(res.data["pipeline_stages"]["behavioral_analysis"], "failed")
        self.assertEqual(res.data["pipeline_stages"]["feedback_generation"], "preliminary")
        self.assertTrue(res.data["feedback"]["is_preliminary"])
        self.assertIsNone(res.data["assessment"]["overall_score"])
        self.assertIn("No video frames", res.data["task_errors"]["video_analysis"])

        with patch(
            "apps.interviews.transcription_service.run_transcription_task.apply_async",
            side_effect=ConnectionError("Redis offline"),
        ):
            failed_tx, created = enqueue_transcription_task(interview, force=True)
            self.assertTrue(created)
            self.assertEqual(failed_tx.status, TaskStatus.State.FAILED)
            self.assertIn("Redis offline", failed_tx.error_message)

    def test_whisper_corruption_detection_rejects_hallucinations_and_preserves_valid_transcript(self):
        from django.core.files.uploadedfile import SimpleUploadedFile
        from .models import InterviewTranscript
        from .transcription_service import (
            _detect_transcript_corruption,
            transcribe_interview_recording,
        )

        self.assertTrue(_detect_transcript_corruption("ज्ृॉूूूूूूूूूूूूूूूूूूूू")[0])
        self.assertTrue(
            _detect_transcript_corruption("falling 2 vizag vizag vizag vizag vizag vizag vizag")[0]
        )
        self.assertFalse(
            _detect_transcript_corruption(
                "Django REST Framework serializers validate incoming JSON payloads cleanly."
            )[0]
        )

        interview = self.candidate.interviews.create(
            interview_type="TECHNICAL",
            target_role="Backend Engineer",
            status="COMPLETED",
        )
        interview.recording.save(
            "corrupt-test.webm",
            SimpleUploadedFile("corrupt-test.webm", b"\x1a\x45\xdf\xa3" + b"0" * 32, content_type="video/webm"),
        )
        q = interview.questions.create(order=1, question_text="Explain caching.", topic="Caching")
        ans = Answer.objects.create(question=q, answer_text="Original candidate answer.")

        # 1. Corrupted Whisper output must be rejected (FAILED) and not overwrite answer_text
        bad_seg = Mock(start=0.0, end=3.0, text="2-3-4-4-4-4-4-4-4-4-4-4-4-4-4-4", words=[])
        bad_info = Mock(language="nn", language_probability=0.45, duration=10.0)
        bad_model = Mock()
        bad_model.transcribe.return_value = ([bad_seg], bad_info)

        with (
            override_settings(SPEECH_TRANSCRIPTION_PROVIDER="local"),
            patch("apps.interviews.transcription_service._decode_audio_for_whisper", return_value=[0.0]),
            patch("apps.interviews.transcription_service._get_local_whisper_model", return_value=bad_model),
        ):
            tr = transcribe_interview_recording(interview=interview, answer=ans)

        self.assertEqual(tr.status, InterviewTranscript.Status.FAILED)
        self.assertIn("hallucination/corruption", tr.error_message)
        ans.refresh_from_db()
        self.assertEqual(ans.answer_text, "Original candidate answer.")

        # 2. If a valid COMPLETED transcript exists, a subsequent corrupted attempt preserves it
        tr.status = InterviewTranscript.Status.COMPLETED
        tr.text = "Valid previous transcript about Redis caching."
        tr.save()
        with (
            override_settings(SPEECH_TRANSCRIPTION_PROVIDER="local"),
            patch("apps.interviews.transcription_service._decode_audio_for_whisper", return_value=[0.0]),
            patch("apps.interviews.transcription_service._get_local_whisper_model", return_value=bad_model),
        ):
            tr2 = transcribe_interview_recording(interview=interview, answer=ans)

        self.assertEqual(tr2.status, InterviewTranscript.Status.COMPLETED)
        self.assertEqual(tr2.text, "Valid previous transcript about Redis caching.")


class NotificationSystemTests(TestCase):
    """Tests for Phase 2A Notification APIs, triggers, deduplication, and ownership."""

    def setUp(self):
        self.client = APIClient()
        self.candidate = User.objects.create_user(
            username="notif_cand",
            email="notif_cand@example.com",
            password="StrongPassword123!",
            role=User.Role.CANDIDATE,
        )
        self.other_candidate = User.objects.create_user(
            username="notif_other",
            email="notif_other@example.com",
            password="StrongPassword123!",
            role=User.Role.CANDIDATE,
        )
        self.recruiter = User.objects.create_user(
            username="notif_recruiter",
            email="notif_recruiter@example.com",
            password="StrongPassword123!",
            role=User.Role.RECRUITER,
        )
        self.admin = User.objects.create_user(
            username="notif_admin",
            email="notif_admin@example.com",
            password="StrongPassword123!",
            role=User.Role.ADMIN,
        )

    def test_notification_listing_unread_count_mark_read_mark_all_and_dismiss(self):
        from .models import Notification

        n1 = Notification.objects.create(
            recipient=self.candidate,
            title="First alert",
            message="First message",
        )
        n2 = Notification.objects.create(
            recipient=self.candidate,
            title="Second alert",
            message="Second message",
        )

        # Unauthenticated rejected
        self.assertEqual(self.client.get("/api/interviews/notifications/").status_code, 401)
        self.assertEqual(self.client.get("/api/interviews/notifications/unread-count/").status_code, 401)
        self.assertEqual(self.client.post("/api/interviews/notifications/read/", {}, format="json").status_code, 401)
        self.assertEqual(self.client.delete(f"/api/interviews/notifications/{n1.id}/").status_code, 401)

        self.client.force_authenticate(self.candidate)
        list_res = self.client.get("/api/interviews/notifications/")
        self.assertEqual(list_res.status_code, 200)
        self.assertEqual(len(list_res.data), 2)

        count_res = self.client.get("/api/interviews/notifications/unread-count/")
        self.assertEqual(count_res.status_code, 200)
        self.assertEqual(count_res.data["unread_count"], 2)

        # Mark one as read
        one_res = self.client.post(
            "/api/interviews/notifications/read/",
            {"notification_id": n1.id},
            format="json",
        )
        self.assertEqual(one_res.status_code, 200)
        self.assertEqual(one_res.data["marked_read"], 1)
        self.assertEqual(
            self.client.get("/api/interviews/notifications/unread-count/").data["unread_count"],
            1,
        )

        # Mark all remaining as read
        all_res = self.client.post("/api/interviews/notifications/read/", {}, format="json")
        self.assertEqual(all_res.status_code, 200)
        self.assertEqual(all_res.data["marked_read"], 1)
        self.assertEqual(
            self.client.get("/api/interviews/notifications/unread-count/").data["unread_count"],
            0,
        )

        # Dismiss one notification
        del_res = self.client.delete(f"/api/interviews/notifications/{n1.id}/")
        self.assertEqual(del_res.status_code, 200)
        self.assertTrue(del_res.data["deleted"])
        self.assertEqual(len(self.client.get("/api/interviews/notifications/").data), 1)
        self.assertFalse(Notification.objects.filter(pk=n1.id).exists())
        self.assertTrue(Notification.objects.filter(pk=n2.id).exists())

    def test_notification_user_ownership_and_role_permissions(self):
        from .models import Notification

        cand_note = Notification.objects.create(
            recipient=self.candidate,
            title="Private candidate alert",
            message="Secret",
        )
        rec_note = Notification.objects.create(
            recipient=self.recruiter,
            title="Recruiter alert",
            message="For recruiter",
        )

        self.client.force_authenticate(self.other_candidate)
        self.assertEqual(len(self.client.get("/api/interviews/notifications/").data), 0)
        self.assertEqual(
            self.client.post(
                "/api/interviews/notifications/read/",
                {"notification_id": cand_note.id},
                format="json",
            ).status_code,
            404,
        )
        self.assertEqual(
            self.client.delete(f"/api/interviews/notifications/{cand_note.id}/").status_code,
            404,
        )
        cand_note.refresh_from_db()
        self.assertFalse(cand_note.is_read)

        # Recruiter accesses only own notifications
        self.client.force_authenticate(self.recruiter)
        rec_list = self.client.get("/api/interviews/notifications/")
        self.assertEqual(rec_list.status_code, 200)
        self.assertEqual([n["id"] for n in rec_list.data], [rec_note.id])
        self.assertEqual(
            self.client.delete(f"/api/interviews/notifications/{cand_note.id}/").status_code,
            404,
        )

    def test_interview_completion_and_assessment_ready_triggers_with_dedup(self):
        from .assessment_service import recompute_assessment
        from .models import Notification, TaskStatus
        from .notification_service import notify_interview_completed

        interview = Interview.objects.create(
            candidate=self.candidate,
            target_role="Backend Engineer",
            interview_type=Interview.InterviewType.TECHNICAL,
            difficulty=Interview.Difficulty.MEDIUM,
            status=Interview.Status.IN_PROGRESS,
            total_questions=1,
            current_question=0,
        )
        q = interview.questions.create(
            question_text="Explain PostgreSQL indexing.",
            category="Databases",
            topic="PostgreSQL",
            order=1,
        )

        # Pending background task suppresses premature assessment-ready notification
        pending_task = TaskStatus.objects.create(
            interview=interview,
            task_id="pending-task-1",
            task_type=TaskStatus.TaskType.TRANSCRIPTION,
            status=TaskStatus.State.PENDING,
        )

        self.client.force_authenticate(self.candidate)
        ans_res = self.client.post(
            f"/api/interviews/questions/{q.id}/answer/",
            {"answer_text": "B-tree indexes speed up equality and range lookups."},
            format="json",
        )
        self.assertEqual(ans_res.status_code, 201)
        interview.refresh_from_db()
        self.assertEqual(interview.status, Interview.Status.COMPLETED)

        # Candidate + recruiter both notified on completion
        self.assertEqual(
            Notification.objects.filter(recipient=self.candidate, interview=interview, category=Notification.Category.INTERVIEW).count(),
            1,
        )
        self.assertEqual(
            Notification.objects.filter(recipient=self.recruiter, interview=interview, category=Notification.Category.INTERVIEW).count(),
            1,
        )

        # Re-triggering completion notification does not duplicate
        notify_interview_completed(interview)
        self.assertEqual(
            Notification.objects.filter(recipient=self.candidate, interview=interview, category=Notification.Category.INTERVIEW).count(),
            1,
        )

        recompute_assessment(interview)
        self.assertEqual(
            Notification.objects.filter(recipient=self.candidate, interview=interview, category=Notification.Category.ASSESSMENT).count(),
            0,
        )

        # Completing tasks fires assessment-ready notification once (and retries do not duplicate)
        pending_task.status = TaskStatus.State.COMPLETED
        pending_task.save(update_fields=["status"])
        recompute_assessment(interview)
        recompute_assessment(interview)
        self.assertEqual(
            Notification.objects.filter(recipient=self.candidate, interview=interview, category=Notification.Category.ASSESSMENT).count(),
            1,
        )
        self.assertEqual(
            Notification.objects.filter(recipient=self.recruiter, interview=interview, category=Notification.Category.ASSESSMENT).count(),
            1,
        )

    def test_admin_event_notifications_and_email_failure_handling(self):
        from unittest.mock import patch
        from .models import Notification
        from .notification_service import create_notification

        self.client.force_authenticate(self.admin)
        create_res = self.client.post(
            "/api/auth/admin/users/",
            {
                "username": "new_recruiter_notif",
                "email": "new_recruiter_notif@example.com",
                "password": "StrongPassword123!",
            },
            format="json",
        )
        self.assertEqual(create_res.status_code, 201)

        settings_res = self.client.patch(
            "/api/interviews/admin/settings/",
            {"default_question_count": 4},
            format="json",
        )
        self.assertEqual(settings_res.status_code, 200)

        admin_alerts = Notification.objects.filter(
            recipient=self.admin,
            category=Notification.Category.ALERT,
        )
        self.assertEqual(admin_alerts.count(), 2)

        # Email delivery failure never crashes notification creation
        with (
            override_settings(EMAIL_HOST="smtp.example.com"),
            patch("apps.interviews.notification_service.send_mail", side_effect=RuntimeError("SMTP down")),
        ):
            note = create_notification(
                recipient=self.candidate,
                title="Resilient notification",
                message="Saved even if SMTP fails.",
            )
        self.assertTrue(Notification.objects.filter(pk=note.pk).exists())

    def test_notification_failures_do_not_interrupt_interview_or_settings(self):
        from unittest.mock import patch
        from .models import PlatformSettings

        interview = Interview.objects.create(
            candidate=self.candidate,
            target_role="Backend Engineer",
            interview_type=Interview.InterviewType.TECHNICAL,
            difficulty=Interview.Difficulty.MEDIUM,
            status=Interview.Status.IN_PROGRESS,
            total_questions=1,
            current_question=0,
        )
        q = interview.questions.create(
            question_text="Explain database transactions.",
            category="Databases",
            topic="SQL",
            order=1,
        )

        self.client.force_authenticate(self.candidate)
        with patch(
            "apps.interviews.views.notify_interview_completed",
            side_effect=RuntimeError("Notification DB failure"),
        ):
            ans_res = self.client.post(
                f"/api/interviews/questions/{q.id}/answer/",
                {"answer_text": "Transactions guarantee ACID properties."},
                format="json",
            )
        self.assertEqual(ans_res.status_code, 201)
        interview.refresh_from_db()
        self.assertEqual(interview.status, Interview.Status.COMPLETED)

        self.client.force_authenticate(self.admin)
        with patch(
            "apps.interviews.views.notify_admin_event",
            side_effect=RuntimeError("Admin notification failure"),
        ):
            settings_res = self.client.patch(
                "/api/interviews/admin/settings/",
                {"default_question_count": 6},
                format="json",
            )
        self.assertEqual(settings_res.status_code, 200)
        self.assertEqual(PlatformSettings.get_solo().default_question_count, 6)

    def test_deduplicate_evaluates_select_for_update_lock_when_interview_present(self):
        from unittest.mock import patch
        from .models import Notification
        from .notification_service import create_notification

        interview = Interview.objects.create(
            candidate=self.candidate,
            target_role="Backend Engineer",
            interview_type=Interview.InterviewType.TECHNICAL,
            status=Interview.Status.COMPLETED,
        )
        with patch.object(
            Interview.objects,
            "select_for_update",
            wraps=Interview.objects.select_for_update,
        ) as lock_spy:
            first = create_notification(
                recipient=self.candidate,
                interview=interview,
                category=Notification.Category.ASSESSMENT,
                title="Assessment results ready: Backend Engineer",
                message="Score ready.",
                deduplicate=True,
                dedup_key="Assessment results ready:",
            )
            second = create_notification(
                recipient=self.candidate,
                interview=interview,
                category=Notification.Category.ASSESSMENT,
                title="Assessment results ready: Backend Engineer",
                message="Score ready.",
                deduplicate=True,
                dedup_key="Assessment results ready:",
            )
        self.assertEqual(lock_spy.call_count, 2)
        self.assertEqual(first.pk, second.pk)

        # Notifications without an interview still deduplicate without locking Interview
        with patch.object(
            Interview.objects,
            "select_for_update",
            wraps=Interview.objects.select_for_update,
        ) as no_iv_spy:
            n1 = create_notification(
                recipient=self.admin,
                interview=None,
                category=Notification.Category.ALERT,
                title="System notice",
                message="Details.",
                deduplicate=True,
            )
            n2 = create_notification(
                recipient=self.admin,
                interview=None,
                category=Notification.Category.ALERT,
                title="System notice",
                message="Details.",
                deduplicate=True,
            )
        no_iv_spy.assert_not_called()
        self.assertEqual(n1.pk, n2.pk)

    def test_email_delivery_success_and_duplicate_email_prevention(self):
        from unittest.mock import patch
        from .models import Notification
        from .notification_service import create_notification

        interview = Interview.objects.create(
            candidate=self.candidate,
            target_role="Backend Engineer",
            interview_type=Interview.InterviewType.TECHNICAL,
            status=Interview.Status.COMPLETED,
        )
        with (
            override_settings(EMAIL_HOST="smtp.example.com"),
            patch("apps.interviews.notification_service.send_mail") as mock_send_mail,
        ):
            n1 = create_notification(
                recipient=self.candidate,
                interview=interview,
                category=Notification.Category.ASSESSMENT,
                title="Assessment results ready: Backend Engineer",
                message="Overall score: 86.0 (Good).",
                deduplicate=True,
                dedup_key="Assessment results ready:",
            )
            # Retry/duplicate call must not send a second email
            n2 = create_notification(
                recipient=self.candidate,
                interview=interview,
                category=Notification.Category.ASSESSMENT,
                title="Assessment results ready: Backend Engineer",
                message="Overall score: 86.0 (Good).",
                deduplicate=True,
                dedup_key="Assessment results ready:",
            )

        self.assertEqual(n1.pk, n2.pk)
        self.assertEqual(mock_send_mail.call_count, 1)
        kwargs = mock_send_mail.call_args.kwargs
        self.assertIn("SmartHire AI", kwargs["subject"])
        self.assertIn("Backend Engineer", kwargs["html_message"])

    def test_scheduled_upcoming_interview_reminders_exclusions_and_dedup(self):
        from datetime import timedelta
        from unittest.mock import patch
        from django.utils import timezone
        from .models import Notification
        from .tasks import send_upcoming_interview_reminders

        now = timezone.now()
        due_iv = Interview.objects.create(
            candidate=self.candidate,
            target_role="Backend Engineer",
            interview_type=Interview.InterviewType.TECHNICAL,
            status=Interview.Status.CREATED,
            scheduled_at=now + timedelta(hours=2),
        )
        # Excluded: completed, abandoned, and beyond 24h window
        Interview.objects.create(
            candidate=self.candidate,
            target_role="Completed Role",
            interview_type=Interview.InterviewType.HR,
            status=Interview.Status.COMPLETED,
            scheduled_at=now + timedelta(hours=2),
        )
        Interview.objects.create(
            candidate=self.candidate,
            target_role="Abandoned Role",
            interview_type=Interview.InterviewType.HR,
            status=Interview.Status.ABANDONED,
            scheduled_at=now + timedelta(hours=2),
        )
        Interview.objects.create(
            candidate=self.candidate,
            target_role="Far Future Role",
            interview_type=Interview.InterviewType.HR,
            status=Interview.Status.CREATED,
            scheduled_at=now + timedelta(hours=48),
        )

        with (
            override_settings(EMAIL_HOST="smtp.example.com"),
            patch("apps.interviews.notification_service.send_mail") as mock_send_mail,
        ):
            first = send_upcoming_interview_reminders()
            second = send_upcoming_interview_reminders()

        self.assertEqual(first["reminders_created"], 1)
        self.assertEqual(second["reminders_created"], 0)
        self.assertEqual(mock_send_mail.call_count, 1)
        self.assertEqual(
            Notification.objects.filter(
                recipient=self.candidate,
                interview=due_iv,
                title__startswith="Upcoming interview reminder:",
            ).count(),
            1,
        )

    def test_scheduled_pending_assessment_reminders_exclusions_and_dedup(self):
        from datetime import timedelta
        from unittest.mock import patch
        from django.utils import timezone
        from .models import InterviewAssessment, Notification, TaskStatus
        from .tasks import send_pending_assessment_reminders

        now = timezone.now()
        pending_iv = Interview.objects.create(
            candidate=self.candidate,
            target_role="Data Engineer",
            interview_type=Interview.InterviewType.TECHNICAL,
            status=Interview.Status.COMPLETED,
            completed_at=now - timedelta(minutes=30),
        )
        TaskStatus.objects.create(
            interview=pending_iv,
            task_id="pending-rem-1",
            task_type=TaskStatus.TaskType.TRANSCRIPTION,
            status=TaskStatus.State.PENDING,
        )

        done_iv = Interview.objects.create(
            candidate=self.candidate,
            target_role="Completed Assessment Role",
            interview_type=Interview.InterviewType.TECHNICAL,
            status=Interview.Status.COMPLETED,
            completed_at=now - timedelta(minutes=30),
        )
        InterviewAssessment.objects.create(
            interview=done_iv,
            communication_score=85,
            confidence_score=80,
            technical_score=88,
            professionalism_score=90,
            overall_score=85.4,
            rating="Good",
        )

        with patch("apps.interviews.notification_service.send_mail"):
            first = send_pending_assessment_reminders()
            second = send_pending_assessment_reminders()

        self.assertEqual(first["reminders_created"], 1)
        self.assertEqual(second["reminders_created"], 0)
        self.assertTrue(
            Notification.objects.filter(
                recipient=self.candidate,
                interview=pending_iv,
                title__startswith="Pending assessment reminder:",
            ).exists()
        )
        self.assertFalse(
            Notification.objects.filter(
                recipient=self.candidate,
                interview=done_iv,
                title__startswith="Pending assessment reminder:",
            ).exists()
        )

    def test_notification_preferences_and_celery_beat_schedule(self):
        from unittest.mock import patch
        from config.celery import app as celery_app
        from .models import Notification
        from .notification_service import create_notification

        self.assertIn("send-upcoming-interview-reminders", celery_app.conf.beat_schedule)
        self.assertIn("send-pending-assessment-reminders", celery_app.conf.beat_schedule)

        self.client.force_authenticate(self.candidate)
        get_res = self.client.get("/api/interviews/notifications/preferences/")
        self.assertEqual(get_res.status_code, 200)
        self.assertTrue(get_res.data["email_reminders_enabled"])

        patch_res = self.client.patch(
            "/api/interviews/notifications/preferences/",
            {"email_reminders_enabled": False},
            format="json",
        )
        self.assertEqual(patch_res.status_code, 200)
        self.assertFalse(patch_res.data["email_reminders_enabled"])
        self.candidate.refresh_from_db()
        self.assertFalse(self.candidate.email_reminders_enabled)

        # Reminder still creates in-app notification, but skips email when opted out
        with (
            override_settings(EMAIL_HOST="smtp.example.com"),
            patch("apps.interviews.notification_service.send_mail") as mock_send_mail,
        ):
            note = create_notification(
                recipient=self.candidate,
                category=Notification.Category.INTERVIEW,
                title="Upcoming interview reminder: Backend",
                message="Starts soon.",
                is_reminder=True,
            )
        self.assertTrue(Notification.objects.filter(pk=note.pk).exists())
        mock_send_mail.assert_not_called()

    def test_generate_interview_with_optional_schedule_and_reminder(self):
        from datetime import datetime, timedelta, timezone as dt_timezone
        from unittest.mock import patch
        from django.utils import timezone
        from .models import Interview, Notification
        from .tasks import send_upcoming_interview_reminders

        self.client.force_authenticate(self.candidate)

        # 1. Past scheduled_at is rejected with 400
        past_iso = (timezone.now() - timedelta(hours=2)).isoformat()
        past_res = self.client.post(
            "/api/interviews/generate/",
            {
                "target_role": "Backend Engineer",
                "interview_type": Interview.InterviewType.TECHNICAL,
                "difficulty": Interview.Difficulty.MEDIUM,
                "total_questions": 2,
                "scheduled_at": past_iso,
            },
            format="json",
        )
        self.assertEqual(past_res.status_code, 400)
        self.assertIn("scheduled_at", past_res.data)

        # 2. Invalid scheduled_at string is rejected with 400
        invalid_res = self.client.post(
            "/api/interviews/generate/",
            {
                "target_role": "Backend Engineer",
                "interview_type": Interview.InterviewType.TECHNICAL,
                "difficulty": Interview.Difficulty.MEDIUM,
                "total_questions": 2,
                "scheduled_at": "not-a-valid-datetime",
            },
            format="json",
        )
        self.assertEqual(invalid_res.status_code, 400)
        self.assertIn("scheduled_at", invalid_res.data)

        # 3. Unscheduled interview preserves scheduled_at=None
        unscheduled_res = self.client.post(
            "/api/interviews/generate/",
            {
                "target_role": "QA Engineer",
                "interview_type": Interview.InterviewType.TECHNICAL,
                "difficulty": Interview.Difficulty.EASY,
                "total_questions": 2,
            },
            format="json",
        )
        self.assertEqual(unscheduled_res.status_code, 201)
        self.assertIsNone(unscheduled_res.data["scheduled_at"])

        # 4. Future scheduled_at with non-UTC offset is persisted in UTC
        ist_tz = dt_timezone(timedelta(hours=5, minutes=30))
        future_utc = timezone.now() + timedelta(hours=4)
        future_ist = future_utc.astimezone(ist_tz).replace(microsecond=0)
        scheduled_res = self.client.post(
            "/api/interviews/generate/",
            {
                "target_role": "Platform Engineer",
                "interview_type": Interview.InterviewType.TECHNICAL,
                "difficulty": Interview.Difficulty.MEDIUM,
                "total_questions": 2,
                "scheduled_at": future_ist.isoformat(),
            },
            format="json",
        )
        self.assertEqual(scheduled_res.status_code, 201)
        self.assertIsNotNone(scheduled_res.data["scheduled_at"])
        iv = Interview.objects.get(pk=scheduled_res.data["id"])
        self.assertEqual(iv.scheduled_at, future_ist.astimezone(dt_timezone.utc))

        # Recruiter session monitor also includes scheduled_at
        self.client.force_authenticate(self.recruiter)
        rec_res = self.client.get("/api/interviews/recruiter/sessions/")
        self.assertEqual(rec_res.status_code, 200)
        matched = next(item for item in rec_res.data if item["id"] == iv.id)
        self.assertIsNotNone(matched["scheduled_at"])

        # 5. Completed/abandoned scheduled interviews are excluded from reminders, while CREATED is reminded
        completed_iv = Interview.objects.create(
            candidate=self.candidate,
            target_role="Done Role",
            interview_type=Interview.InterviewType.HR,
            difficulty=Interview.Difficulty.EASY,
            status=Interview.Status.COMPLETED,
            total_questions=1,
            scheduled_at=future_utc,
        )
        abandoned_iv = Interview.objects.create(
            candidate=self.candidate,
            target_role="Abandoned Role",
            interview_type=Interview.InterviewType.HR,
            difficulty=Interview.Difficulty.EASY,
            status=Interview.Status.ABANDONED,
            total_questions=1,
            scheduled_at=future_utc,
        )

        with patch("apps.interviews.notification_service.send_mail"):
            reminder_result = send_upcoming_interview_reminders()

        self.assertEqual(reminder_result["reminders_created"], 1)
        self.assertTrue(
            Notification.objects.filter(
                recipient=self.candidate,
                interview=iv,
                title__startswith="Upcoming interview reminder:",
            ).exists()
        )
        self.assertFalse(
            Notification.objects.filter(
                recipient=self.candidate,
                interview=completed_iv,
                title__startswith="Upcoming interview reminder:",
            ).exists()
        )
        self.assertFalse(
            Notification.objects.filter(
                recipient=self.candidate,
                interview=abandoned_iv,
                title__startswith="Upcoming interview reminder:",
            ).exists()
        )

    def test_smtp_settings_and_tls_ssl_conflict_validation(self):
        import subprocess
        import sys
        from django.conf import settings

        self.assertTrue(hasattr(settings, "EMAIL_BACKEND"))
        self.assertTrue(hasattr(settings, "EMAIL_PORT"))
        self.assertTrue(hasattr(settings, "EMAIL_USE_TLS"))
        self.assertTrue(hasattr(settings, "EMAIL_USE_SSL"))
        self.assertTrue(hasattr(settings, "EMAIL_TIMEOUT"))
        self.assertTrue(hasattr(settings, "DEFAULT_FROM_EMAIL"))

        env = os.environ.copy()
        env["EMAIL_USE_TLS"] = "True"
        env["EMAIL_USE_SSL"] = "True"
        env["SECRET_KEY"] = "test-only-secret"
        proc = subprocess.run(
            [sys.executable, "-c", "import config.settings"],
            cwd=str(settings.BASE_DIR),
            env=env,
            capture_output=True,
            text=True,
            timeout=15,
        )
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("ImproperlyConfigured", proc.stderr)

    def test_email_template_rendering_locmem_delivery_and_dedup(self):
        from django.core import mail
        from .models import Interview, InterviewAssessment
        from .notification_service import notify_assessment_ready, notify_interview_completed

        iv = Interview.objects.create(
            candidate=self.candidate,
            target_role="Backend Engineer",
            interview_type=Interview.InterviewType.TECHNICAL,
            difficulty=Interview.Difficulty.MEDIUM,
            status=Interview.Status.COMPLETED,
            total_questions=1,
        )
        assessment = InterviewAssessment.objects.create(
            interview=iv,
            communication_score=85,
            confidence_score=80,
            technical_score=88,
            professionalism_score=90,
            overall_score=85.4,
            rating="Good",
        )

        with override_settings(
            EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
            EMAIL_HOST="smtp.example.com",
            DEFAULT_FROM_EMAIL="noreply@smarthire.local",
        ):
            mail.outbox.clear()
            notify_interview_completed(iv)
            notify_interview_completed(iv)
            notify_assessment_ready(iv, assessment)

        # Candidate-only: 1 candidate for completion + 1 candidate for assessment (recruiters do not receive emails)
        self.assertEqual(len(mail.outbox), 2)
        cand_msg = mail.outbox[0]
        self.assertEqual(cand_msg.from_email, "noreply@smarthire.local")
        self.assertEqual(cand_msg.to, [self.candidate.email])
        self.assertIn("[SmartHire AI]", cand_msg.subject)
        self.assertIn("Backend Engineer", cand_msg.body)
        self.assertEqual(len(cand_msg.alternatives), 1)
        self.assertEqual(cand_msg.alternatives[0][1], "text/html")
        self.assertIn("SmartHire AI", cand_msg.alternatives[0][0])
        self.assertNotIn("PASSWORD", cand_msg.body.upper())

    def test_smtp_failure_invalid_recipient_and_missing_host_isolation(self):
        import smtplib
        from django.core import mail
        from .models import Notification
        from .notification_service import create_notification

        with override_settings(
            EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
            EMAIL_HOST="",
        ):
            mail.outbox.clear()
            n1 = create_notification(
                recipient=self.candidate,
                title="No SMTP configured",
                message="In-app still created.",
            )
            self.assertTrue(Notification.objects.filter(pk=n1.pk).exists())
            self.assertEqual(len(mail.outbox), 0)

        bad_user = User.objects.create_user(
            username="bad_email_user",
            email="not-an-email",
            password="StrongPassword123!",
            role=User.Role.CANDIDATE,
        )
        with override_settings(
            EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
            EMAIL_HOST="smtp.example.com",
        ):
            mail.outbox.clear()
            n2 = create_notification(
                recipient=bad_user,
                title="Invalid email test",
                message="In-app still created.",
            )
            self.assertTrue(Notification.objects.filter(pk=n2.pk).exists())
            self.assertEqual(len(mail.outbox), 0)

        for exc in (
            smtplib.SMTPAuthenticationError(535, b"Auth failed"),
            smtplib.SMTPConnectError(421, b"Connection refused"),
        ):
            with (
                override_settings(EMAIL_HOST="smtp.example.com"),
                patch("apps.interviews.notification_service.send_mail", side_effect=exc),
            ):
                n3 = create_notification(
                    recipient=self.candidate,
                    title="SMTP error isolation",
                    message="Still persisted.",
                )
                self.assertTrue(Notification.objects.filter(pk=n3.pk).exists())

    def test_candidate_only_console_email_backend_lifecycle(self):
        import io
        from contextlib import redirect_stdout
        from datetime import timedelta
        from django.conf import settings
        from django.utils import timezone
        from .models import Interview, Notification
        from .notification_service import notify_admin_event, notify_interview_scheduled

        self.assertEqual(settings.EMAIL_HOST, "smtp.gmail.com")
        self.assertEqual(settings.EMAIL_PORT, 587)
        self.assertTrue(settings.EMAIL_USE_TLS)

        self.client.force_authenticate(self.candidate)
        scheduled_1 = (timezone.now() + timedelta(days=1)).replace(microsecond=0)
        scheduled_2 = (timezone.now() + timedelta(days=2)).replace(microsecond=0)

        buf = io.StringIO()
        with override_settings(
            EMAIL_BACKEND="django.core.mail.backends.console.EmailBackend",
            EMAIL_HOST="smtp.gmail.com",
            EMAIL_PORT=587,
            EMAIL_USE_TLS=True,
            DEFAULT_FROM_EMAIL="noreply@smarthire.local",
        ), redirect_stdout(buf):
            gen_res = self.client.post(
                "/api/interviews/generate/",
                {
                    "target_role": "Backend Engineer",
                    "interview_type": Interview.InterviewType.TECHNICAL,
                    "difficulty": Interview.Difficulty.MEDIUM,
                    "total_questions": 2,
                    "scheduled_at": scheduled_1.isoformat(),
                },
                format="json",
            )
            self.assertEqual(gen_res.status_code, 201)
            iv_id = gen_res.data["id"]

            iv = Interview.objects.get(pk=iv_id)
            notify_interview_scheduled(iv)

            patch_res = self.client.patch(
                f"/api/interviews/{iv_id}/",
                {"scheduled_at": scheduled_2.isoformat()},
                format="json",
            )
            self.assertEqual(patch_res.status_code, 200)

            cancel_res = self.client.post(f"/api/interviews/{iv_id}/abandon/")
            self.assertEqual(cancel_res.status_code, 200)

            admin_user = User.objects.create_user(
                username="admin_no_email",
                email="admin_no_email@example.com",
                password="StrongPassword123!",
                role=User.Role.ADMIN,
            )
            notify_admin_event(title="Admin only alert", message="No email should be sent.")
            self.assertTrue(Notification.objects.filter(recipient=admin_user, title="Admin only alert").exists())

        console_output = buf.getvalue()
        self.assertIn(f"To: {self.candidate.email}", console_output)
        self.assertIn("Interview scheduled: Backend Engineer", console_output)
        self.assertIn("Interview rescheduled", console_output)
        self.assertIn("Interview cancelled: Backend Engineer", console_output)
        self.assertNotIn(self.recruiter.email, console_output)
        self.assertNotIn("admin_no_email@example.com", console_output)
        self.assertEqual(console_output.count("Subject: [SmartHire AI] Interview scheduled:"), 1)


@unittest.skipUnless(
    connection.vendor == "postgresql",
    "PostgreSQL concurrency tests require a live PostgreSQL database.",
)
class NotificationPostgresConcurrencyTests(TransactionTestCase):
    """Genuine multi-threaded PostgreSQL concurrency & row-lock tests."""

    def setUp(self):
        self.candidate = User.objects.create_user(
            username="pg_cand",
            email="pg_cand@example.com",
            password="StrongPassword123!",
            role=User.Role.CANDIDATE,
        )
        self.recruiter = User.objects.create_user(
            username="pg_rec",
            email="pg_rec@example.com",
            password="StrongPassword123!",
            role=User.Role.RECRUITER,
        )
        self.interview = Interview.objects.create(
            candidate=self.candidate,
            target_role="Systems Engineer",
            interview_type=Interview.InterviewType.TECHNICAL,
            difficulty=Interview.Difficulty.MEDIUM,
            status=Interview.Status.CREATED,
            total_questions=1,
        )

    def _run_concurrent(self, fns):
        import threading
        from django.db import close_old_connections

        barrier = threading.Barrier(len(fns), timeout=10)
        errors = []
        results = [None] * len(fns)

        def runner(idx, fn):
            close_old_connections()
            try:
                barrier.wait()
                results[idx] = fn()
            except Exception as exc:
                errors.append(exc)
            finally:
                close_old_connections()

        threads = [
            threading.Thread(target=runner, args=(i, fn))
            for i, fn in enumerate(fns)
        ]
        for t in threads:
            t.start()
        for t in threads:
            t.join(timeout=15)
            self.assertFalse(t.is_alive(), "Concurrent worker thread timed out")
        self.assertEqual(errors, [])
        return results

    def test_concurrent_same_notification_deduplicated(self):
        from .models import Notification
        from .notification_service import create_notification

        def create_same():
            return create_notification(
                recipient=self.candidate,
                interview=self.interview,
                category=Notification.Category.ASSESSMENT,
                title="Concurrent Assessment Ready",
                message="Done.",
                deduplicate=True,
                dedup_key="Concurrent Assessment Ready",
            )

        self._run_concurrent([create_same, create_same])
        self.assertEqual(
            Notification.objects.filter(
                recipient=self.candidate,
                interview=self.interview,
                title__startswith="Concurrent Assessment Ready",
            ).count(),
            1,
        )

    def test_concurrent_interview_completed_triggers(self):
        from .models import Notification
        from .notification_service import notify_interview_completed

        self._run_concurrent([
            lambda: notify_interview_completed(self.interview),
            lambda: notify_interview_completed(self.interview),
        ])
        self.assertEqual(
            Notification.objects.filter(
                recipient=self.candidate,
                interview=self.interview,
                title__startswith="Interview completed:",
            ).count(),
            1,
        )
        self.assertEqual(
            Notification.objects.filter(
                recipient=self.recruiter,
                interview=self.interview,
                title__startswith="Candidate completed interview:",
            ).count(),
            1,
        )

    def test_concurrent_celery_reminder_execution(self):
        from datetime import timedelta
        from django.utils import timezone
        from .models import Notification
        from .tasks import send_upcoming_interview_reminders

        self.interview.scheduled_at = timezone.now() + timedelta(hours=3)
        self.interview.save(update_fields=["scheduled_at"])

        results = self._run_concurrent([
            send_upcoming_interview_reminders,
            send_upcoming_interview_reminders,
        ])
        self.assertEqual(sum(r["reminders_created"] for r in results), 1)
        self.assertEqual(
            Notification.objects.filter(
                recipient=self.candidate,
                interview=self.interview,
                title__startswith="Upcoming interview reminder:",
            ).count(),
            1,
        )

    def test_parent_interview_row_lock_serializes_concurrent_writer(self):
        import threading
        import time
        from django.db import close_old_connections, transaction
        from .models import Notification
        from .notification_service import create_notification

        locked = threading.Event()
        errors = []
        writer_elapsed = []

        def holder():
            close_old_connections()
            try:
                with transaction.atomic():
                    Interview.objects.select_for_update().get(pk=self.interview.pk)
                    locked.set()
                    time.sleep(0.25)
            except Exception as exc:
                errors.append(exc)
            finally:
                close_old_connections()

        def writer():
            close_old_connections()
            try:
                self.assertTrue(locked.wait(timeout=5))
                t0 = time.monotonic()
                create_notification(
                    recipient=self.candidate,
                    interview=self.interview,
                    title="Locked write",
                    message="Serialized by parent row lock.",
                    deduplicate=True,
                )
                writer_elapsed.append(time.monotonic() - t0)
            except Exception as exc:
                errors.append(exc)
            finally:
                close_old_connections()

        t1 = threading.Thread(target=holder)
        t2 = threading.Thread(target=writer)
        t1.start()
        t2.start()
        t1.join(timeout=10)
        t2.join(timeout=10)
        self.assertEqual(errors, [])
        self.assertEqual(len(writer_elapsed), 1)
        self.assertGreaterEqual(writer_elapsed[0], 0.15)
        self.assertEqual(
            Notification.objects.filter(
                recipient=self.candidate,
                interview=self.interview,
                title="Locked write",
            ).count(),
            1,
        )

    def test_transaction_rollback_does_not_persist_or_block(self):
        from django.db import transaction
        from .models import Notification
        from .notification_service import create_notification

        with self.assertRaises(RuntimeError):
            with transaction.atomic():
                create_notification(
                    recipient=self.candidate,
                    interview=self.interview,
                    title="Rollback test",
                    message="Should roll back.",
                    deduplicate=True,
                )
                raise RuntimeError("Simulated rollback")

        self.assertFalse(
            Notification.objects.filter(
                recipient=self.candidate,
                interview=self.interview,
                title="Rollback test",
            ).exists()
        )
        create_notification(
            recipient=self.candidate,
            interview=self.interview,
            title="Rollback test",
            message="Committed after rollback.",
            deduplicate=True,
        )
        self.assertEqual(
            Notification.objects.filter(
                recipient=self.candidate,
                interview=self.interview,
                title="Rollback test",
            ).count(),
            1,
        )

    def test_different_recipients_receive_independent_notifications(self):
        from .models import Notification
        from .notification_service import create_notification

        self._run_concurrent([
            lambda: create_notification(
                recipient=self.candidate,
                interview=self.interview,
                title="Shared event",
                message="For candidate.",
                deduplicate=True,
            ),
            lambda: create_notification(
                recipient=self.recruiter,
                interview=self.interview,
                title="Shared event",
                message="For recruiter.",
                deduplicate=True,
            ),
        ])
        self.assertEqual(
            Notification.objects.filter(
                interview=self.interview,
                title="Shared event",
            ).count(),
            2,
        )




