from datetime import timedelta
from django.core import mail
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient
from rest_framework import status
from users.models import User
from .models import Notification, InterviewReminder
from .services import notify_user


class Milestone4NotificationsAndRemindersTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.candidate = User.objects.create_user('notif_cand', 'nc@test.com', 'Pass1234', role='candidate')
        self.recruiter = User.objects.create_user('notif_rec', 'nr@test.com', 'Pass1234', role='recruiter')

    def test_notifications_list_and_mark_read(self):
        n1 = notify_user(
            self.candidate,
            title='Assessment Ready',
            message='Score 85%',
            category='report_ready',
            link='/interview/report/1',
            send_email=True,
        )
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn('Assessment Ready', mail.outbox[0].subject)

        self.client.force_authenticate(user=self.candidate)
        list_res = self.client.get('/api/notifications/')
        self.assertEqual(list_res.status_code, status.HTTP_200_OK)
        self.assertEqual(list_res.data['unread_count'], 1)

        read_res = self.client.post(f'/api/notifications/{n1.id}/read/')
        self.assertEqual(read_res.status_code, status.HTTP_200_OK)
        self.assertTrue(read_res.data['is_read'])

        all_res = self.client.post('/api/notifications/read-all/')
        self.assertEqual(all_res.status_code, status.HTTP_200_OK)

    def test_schedule_and_delete_interview_reminder(self):
        self.client.force_authenticate(user=self.candidate)
        future_dt = (timezone.now() + timedelta(days=2)).isoformat()
        create_res = self.client.post(
            '/api/notifications/reminders/',
            {
                'target_role': 'Backend Engineer',
                'interview_type': 'technical',
                'scheduled_at': future_dt,
                'notes': 'Focus on SQL indexing',
            },
            format='json',
        )
        self.assertEqual(create_res.status_code, status.HTTP_201_CREATED)
        rem_id = create_res.data['id']
        self.assertTrue(create_res.data['email_sent'])
        self.assertTrue(Notification.objects.filter(user=self.candidate, category='reminder').exists())

        del_res = self.client.delete(f'/api/notifications/reminders/{rem_id}/')
        self.assertEqual(del_res.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(InterviewReminder.objects.filter(id=rem_id).exists())

    def test_recruiter_cannot_schedule_candidate_reminder(self):
        self.client.force_authenticate(user=self.recruiter)
        res = self.client.post(
            '/api/notifications/reminders/',
            {'target_role': 'QA', 'scheduled_at': (timezone.now() + timedelta(days=1)).isoformat()},
            format='json',
        )
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)
