import io
import base64
from unittest.mock import patch, MagicMock
from django.test import TestCase
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework.test import APIClient
from rest_framework import status
from users.models import User
from resumes.models import Resume
from services.speech_service import detect_filler_words, analyze_speech_communication
from services.vision_service import analyze_webcam_frame, aggregate_monitoring_metrics
from services.scoring_service import compute_overall_score, compute_rating_label
from .models import InterviewSession, InterviewQuestion, InterviewEvaluation


class InterviewEngineTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.candidate = User.objects.create_user('cand_user', 'cand@test.com', 'Pass1234', role='candidate')
        self.recruiter = User.objects.create_user('rec_user', 'rec@test.com', 'Pass1234', role='recruiter')

        self.resume = Resume.objects.create(
            user=self.candidate,
            text='Python, Django, React, PostgreSQL experience.',
            skills={'technical': ['Python', 'Django', 'React', 'PostgreSQL']},
            summary='Full Stack Engineer'
        )

    def test_create_interview_session_and_generate_questions(self):
        self.client.force_authenticate(user=self.candidate)
        payload = {
            'target_role': 'Full Stack Developer',
            'interview_type': 'technical',
            'difficulty': 'medium',
            'total_questions': 3,
            'resume_id': self.resume.id
        }
        res = self.client.post('/api/interviews/sessions/', payload, format='json')
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertIn('id', res.data)
        self.assertEqual(len(res.data['questions']), 3)
        self.assertEqual(res.data['status'], 'in_progress')

        session_id = res.data['id']
        session = InterviewSession.objects.get(id=session_id)
        self.assertEqual(session.candidate, self.candidate)
        self.assertEqual(session.questions.count(), 3)

    def test_recruiter_cannot_create_or_access_interview_sessions(self):
        self.client.force_authenticate(user=self.recruiter)
        res = self.client.post('/api/interviews/sessions/', {'target_role': 'Backend Dev'}, format='json')
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)

    def test_submit_answer_and_complete_session(self):
        self.client.force_authenticate(user=self.candidate)
        res = self.client.post('/api/interviews/sessions/', {'target_role': 'DevOps', 'total_questions': 2}, format='json')
        session_id = res.data['id']
        q1_id = res.data['questions'][0]['id']
        q2_id = res.data['questions'][1]['id']

        ans1_res = self.client.post(
            f'/api/interviews/sessions/{session_id}/questions/{q1_id}/answer/',
            {'candidate_answer': 'CI/CD pipelines automate builds, unit tests, Docker container creation, and rolling deployments.', 'time_taken_seconds': 45, 'status': 'answered'},
            format='json'
        )
        self.assertEqual(ans1_res.status_code, status.HTTP_200_OK)
        self.assertEqual(ans1_res.data['status'], 'in_progress')

        ans2_res = self.client.post(
            f'/api/interviews/sessions/{session_id}/questions/{q2_id}/answer/',
            {'candidate_answer': 'Kubernetes probes check liveness and readiness for zero-downtime rollouts.', 'time_taken_seconds': 60, 'status': 'answered'},
            format='json'
        )
        self.assertEqual(ans2_res.status_code, status.HTTP_200_OK)
        self.assertEqual(ans2_res.data['status'], 'completed')

    def test_candidate_can_list_their_sessions(self):
        self.client.force_authenticate(user=self.candidate)
        self.client.post('/api/interviews/sessions/', {'target_role': 'Frontend', 'total_questions': 2}, format='json')
        list_res = self.client.get('/api/interviews/sessions/')
        self.assertEqual(list_res.status_code, status.HTTP_200_OK)
        self.assertGreaterEqual(len(list_res.data), 1)


class Milestone3SpeechVisionScoringTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.candidate = User.objects.create_user('m3_cand', 'm3@test.com', 'Pass1234', role='candidate')
        self.other_candidate = User.objects.create_user('m3_other', 'other@test.com', 'Pass1234', role='candidate')
        self.session = InterviewSession.objects.create(
            candidate=self.candidate,
            target_role='Backend Engineer',
            interview_type='technical',
            difficulty='medium',
            status='in_progress',
            total_questions=2,
            time_limit_per_question=120,
        )
        self.q1 = InterviewQuestion.objects.create(
            session=self.session,
            question_text='Explain how indexing improves PostgreSQL query performance and discuss write trade-offs.',
            question_type='technical',
            difficulty='medium',
            order=1,
            expected_answer_points=['B-tree indexing', 'Read speedup vs write overhead', 'EXPLAIN ANALYZE'],
        )
        self.q2 = InterviewQuestion.objects.create(
            session=self.session,
            question_text='How do you resolve an N+1 query issue in Django ORM?',
            question_type='technical',
            difficulty='medium',
            order=2,
            expected_answer_points=['select_related', 'prefetch_related', 'Query profiling'],
        )

    def test_filler_word_detection_and_wpm(self):
        sample_text = "Um, basically I use PostgreSQL indexes, like, to speed up reads, you know, um using B-tree structures."
        filler_info = detect_filler_words(sample_text)
        self.assertGreaterEqual(filler_info['filler_count'], 4)
        self.assertIn('um', filler_info['filler_words'])
        self.assertIn('basically', filler_info['filler_words'])
        self.assertIn('you know', filler_info['filler_words'])

        speech = analyze_speech_communication(sample_text, duration_seconds=10)
        self.assertGreater(speech['wpm'], 50)
        self.assertGreater(speech['communication_score'], 0)
        self.assertIn('grammar_score', speech)
        self.assertIn('pronunciation_score', speech)

    def test_exact_scoring_formula_and_rubric(self):
        # 90*0.30 + 80*0.25 + 100*0.30 + 90*0.15 = 27 + 20 + 30 + 13.5 = 90.5 -> Excellent
        overall = compute_overall_score(90, 80, 100, 90)
        self.assertEqual(overall, 90.5)
        self.assertEqual(compute_rating_label(90.5), 'Excellent')
        self.assertEqual(compute_rating_label(82.0), 'Good')
        self.assertEqual(compute_rating_label(68.0), 'Average')
        self.assertEqual(compute_rating_label(50.0), 'Needs Improvement')
        self.assertEqual(compute_rating_label(35.0), 'Poor')

    def test_opencv_frame_analysis_and_telemetry_endpoint(self):
        import numpy as np
        import cv2

        # Synthesize a blank RGB PNG frame to test OpenCV pipeline end-to-end safely
        img = np.zeros((240, 320, 3), dtype=np.uint8)
        ok, buf = cv2.imencode('.jpg', img)
        self.assertTrue(ok)
        b64_frame = 'data:image/jpeg;base64,' + base64.b64encode(buf.tobytes()).decode('ascii')

        frame_res = analyze_webcam_frame(buf.tobytes())
        self.assertTrue(frame_res['backend_cv'])
        self.assertFalse(frame_res['face_detected'])

        self.client.force_authenticate(user=self.candidate)
        res = self.client.post(
            f'/api/interviews/sessions/{self.session.id}/telemetry/',
            {
                'samples': [
                    {'t': 2, 'eye_contact': True, 'attention': 92, 'engagement': 85, 'emotion': 'Confident', 'confidence': 88},
                    {'t': 4, 'eye_contact': True, 'attention': 88, 'engagement': 80, 'emotion': 'Focused', 'confidence': 84},
                ],
                'frame_base64': b64_frame,
            },
            format='json'
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        metrics = res.data['monitoring_metrics']
        self.assertEqual(metrics['total_frames_analyzed'], 3)
        self.assertIn('eye_contact_percentage', metrics)
        self.assertIn('emotion_distribution', metrics)
        # Internal accumulators must never leak into API output
        self.assertNotIn('_eye_contact_sum', metrics)

    @patch('interviews.views.transcribe_audio_with_groq')
    def test_transcribe_endpoint_with_audio_upload(self, mock_transcribe):
        mock_transcribe.return_value = {
            'text': 'B-tree indexing improves SELECT lookups dramatically, while introducing write amplification on INSERT and UPDATE. EXPLAIN ANALYZE verifies index scans.',
            'duration': 18.5,
            'avg_logprob': -0.15,
            'no_speech_prob': 0.02,
            'model_used': 'whisper-large-v3-turbo',
        }
        self.client.force_authenticate(user=self.candidate)
        fake_audio = SimpleUploadedFile('answer.webm', b'OggS' + b'\x00' * 300, content_type='audio/webm')
        res = self.client.post(
            f'/api/interviews/sessions/{self.session.id}/questions/{self.q1.id}/transcribe/',
            {'audio': fake_audio, 'duration_seconds': 18.5},
            format='multipart'
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertIn('B-tree indexing', res.data['transcript'])
        self.assertIn('wpm', res.data['speech_analysis'])
        self.assertGreater(res.data['speech_analysis']['communication_score'], 0)

    def test_evaluate_session_and_get_report(self):
        self.client.force_authenticate(user=self.candidate)
        # Submit telemetry first
        self.client.post(
            f'/api/interviews/sessions/{self.session.id}/telemetry/',
            {
                'samples': [
                    {'t': 2, 'eye_contact': True, 'attention': 90, 'engagement': 88, 'emotion': 'Confident', 'confidence': 90},
                    {'t': 4, 'eye_contact': True, 'attention': 95, 'engagement': 84, 'emotion': 'Happy', 'confidence': 91},
                ]
            },
            format='json'
        )
        # Submit answers
        self.client.post(
            f'/api/interviews/sessions/{self.session.id}/questions/{self.q1.id}/answer/',
            {
                'candidate_answer': 'PostgreSQL uses B-tree indexing for fast equality and range reads, though indexes add write overhead during inserts and updates. We verify index usage with EXPLAIN ANALYZE.',
                'time_taken_seconds': 40,
                'status': 'answered'
            },
            format='json'
        )
        self.client.post(
            f'/api/interviews/sessions/{self.session.id}/questions/{self.q2.id}/answer/',
            {
                'candidate_answer': 'To solve N+1 queries in Django ORM, use select_related for ForeignKey/OneToOne joins and prefetch_related for ManyToMany relations, along with query profiling.',
                'time_taken_seconds': 35,
                'status': 'answered'
            },
            format='json'
        )

        # Evaluate session
        eval_res = self.client.post(f'/api/interviews/sessions/{self.session.id}/evaluate/')
        self.assertEqual(eval_res.status_code, status.HTTP_200_OK)
        self.assertEqual(eval_res.data['status'], 'completed')
        ev = eval_res.data['evaluation']
        self.assertIsNotNone(ev)
        self.assertGreater(ev['overall_score'], 0)
        self.assertIn(ev['performance_rating'], ['Excellent', 'Good', 'Average', 'Needs Improvement', 'Poor'])
        self.assertIn('strengths', ev)
        self.assertIn('weaknesses', ev)
        self.assertIn('improvement_suggestions', ev)
        self.assertIn('practice_recommendations', ev)
        self.assertIn('learning_resources', ev)
        self.assertIn('behavior_analysis', ev['confidence_breakdown'])

        # Upload session video recording
        fake_vid = SimpleUploadedFile('session.webm', b'\x1a\x45\xdf\xa3' + b'\x00' * 600, content_type='video/webm')
        vid_res = self.client.post(
            f'/api/interviews/sessions/{self.session.id}/recording/',
            {'recording': fake_vid},
            format='multipart'
        )
        self.assertEqual(vid_res.status_code, status.HTTP_200_OK)
        self.assertTrue(vid_res.data['recording_file'])

        # Retrieve report endpoint
        report_res = self.client.get(f'/api/interviews/sessions/{self.session.id}/evaluation/')
        self.assertEqual(report_res.status_code, status.HTTP_200_OK)
        self.assertEqual(report_res.data['evaluation']['overall_score'], ev['overall_score'])

        # Tenant isolation check
        self.client.force_authenticate(user=self.other_candidate)
        unauth_res = self.client.get(f'/api/interviews/sessions/{self.session.id}/evaluation/')
        self.assertEqual(unauth_res.status_code, status.HTTP_404_NOT_FOUND)
