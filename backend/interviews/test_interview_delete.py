from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.core.files.base import ContentFile
from django.test import override_settings
from rest_framework.test import APITestCase

from accounts.models import User
from resumes.models import Resume
from .models import Answer, Assessment, InterviewQuestion, InterviewSession


class InterviewDeleteTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user(username='owner', email='owner@example.test')
        cls.other = User.objects.create_user(username='other', email='other@example.test')
        cls.recruiter = User.objects.create_user(username='recruiter', email='recruiter@example.test', role='recruiter')

    def setUp(self):
        media = self.enterContext(TemporaryDirectory(prefix='smarthire-delete-test-'))
        self.enterContext(override_settings(MEDIA_ROOT=media))
        self.client.force_authenticate(self.owner)

    def interview(self, *, candidate=None, resume=None, status=InterviewSession.Status.ASSESSED):
        owner = candidate or self.owner
        session = InterviewSession.objects.create(candidate=owner, resume=resume, status=status)
        Assessment.objects.create(session=session, status=Assessment.Status.READY)
        return session

    def answer(self, session, order, *, audio=True):
        question = InterviewQuestion.objects.create(
            session=session, order_no=order, question_text='Explain an idea.', category='technical',
        )
        answer = Answer(question=question, candidate=session.candidate, text_answer='Practice text')
        if audio:
            answer.audio_file.save('fixture.webm', ContentFile(b'\x1a\x45\xdf\xa3test audio'), save=False)
        answer.save()
        return answer

    def delete(self, session):
        return self.client.delete(f'/api/interviews/{session.pk}/')

    def test_delete_removes_report_questions_answers_and_audio_but_keeps_other_records(self):
        resume = Resume(owner=self.owner, original_name='fixture.pdf')
        resume.file.save('fixture.pdf', ContentFile(b'%PDF-1.4 fixture'), save=False)
        resume.save()
        session = self.interview(resume=resume)
        first = self.answer(session, 1)
        second = self.answer(session, 2)
        text_only = self.answer(session, 3, audio=False)
        another = self.interview(resume=resume)
        other_audio = self.answer(another, 1)
        storage = first.audio_file.storage

        self.assertEqual(self.delete(session).status_code, 204)
        self.assertFalse(InterviewSession.objects.filter(pk=session.pk).exists())
        self.assertFalse(InterviewQuestion.objects.filter(session_id=session.pk).exists())
        self.assertFalse(Answer.objects.filter(pk__in=[first.pk, second.pk, text_only.pk]).exists())
        self.assertFalse(Assessment.objects.filter(session_id=session.pk).exists())
        self.assertFalse(storage.exists(first.audio_file.name))
        self.assertFalse(storage.exists(second.audio_file.name))
        self.assertTrue(storage.exists(other_audio.audio_file.name))
        self.assertTrue(InterviewSession.objects.filter(pk=another.pk).exists())
        self.assertTrue(Resume.objects.filter(pk=resume.pk).exists())
        self.assertTrue(resume.file.storage.exists(resume.file.name))
        self.assertEqual(self.client.get(f'/api/interviews/{session.pk}/assessment/').status_code, 404)
        self.assertEqual(self.delete(session).status_code, 404)

    def test_other_candidate_gets_404_and_the_interview_and_recording_remain(self):
        session = self.interview(candidate=self.other)
        answer = self.answer(session, 1)

        self.assertEqual(self.delete(session).status_code, 404)
        self.assertTrue(InterviewSession.objects.filter(pk=session.pk).exists())
        self.assertTrue(Assessment.objects.filter(session=session).exists())
        self.assertTrue(answer.audio_file.storage.exists(answer.audio_file.name))

    def test_delete_requires_candidate_access(self):
        session = self.interview()
        self.client.force_authenticate(user=None)
        self.assertEqual(self.delete(session).status_code, 401)
        self.client.force_authenticate(self.recruiter)
        self.assertEqual(self.delete(session).status_code, 403)
        self.assertTrue(InterviewSession.objects.filter(pk=session.pk).exists())

    def test_unfinished_interview_without_an_assessment_can_be_deleted(self):
        session = InterviewSession.objects.create(candidate=self.owner, status=InterviewSession.Status.IN_PROGRESS)
        answer = self.answer(session, 1, audio=False)

        self.assertEqual(self.delete(session).status_code, 204)
        self.assertFalse(Answer.objects.filter(pk=answer.pk).exists())

    def test_a_storage_error_preserves_rows_and_a_retry_removes_remaining_audio(self):
        session = self.interview()
        answers = [self.answer(session, order) for order in (1, 2)]
        storage = answers[0].audio_file.storage
        delete_file = storage.delete
        attempted = []

        def fail_second(name):
            attempted.append(name)
            if len(attempted) == 2:
                raise PermissionError('Fixture file is locked.')
            delete_file(name)

        with patch.object(storage, 'delete', side_effect=fail_second):
            self.assertEqual(self.delete(session).status_code, 503)
        self.assertEqual(len(attempted), 2)
        self.assertFalse(storage.exists(attempted[0]))
        self.assertTrue(storage.exists(attempted[1]))
        self.assertTrue(InterviewSession.objects.filter(pk=session.pk).exists())
        self.assertEqual(Answer.objects.filter(question__session=session).count(), 2)
        self.assertTrue(Assessment.objects.filter(session=session).exists())

        self.assertEqual(self.delete(session).status_code, 204)
        self.assertFalse(InterviewSession.objects.filter(pk=session.pk).exists())
        self.assertFalse(storage.exists(attempted[1]))
