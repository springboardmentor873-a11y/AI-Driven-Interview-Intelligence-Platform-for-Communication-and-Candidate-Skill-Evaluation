from django.db import models
from django.conf import settings


class Notification(models.Model):
    CATEGORIES = [
        ('session_alert', 'Session Alert'),
        ('report_ready', 'Report Ready'),
        ('reminder', 'Interview Reminder'),
        ('system', 'System Notification'),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='notifications',
    )
    title = models.CharField(max_length=160)
    message = models.TextField()
    category = models.CharField(max_length=30, choices=CATEGORIES, default='system')
    link = models.CharField(max_length=255, blank=True)
    is_read = models.BooleanField(default=False)
    email_dispatched = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"[{self.category}] {self.user.username}: {self.title}"


class InterviewReminder(models.Model):
    candidate = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='interview_reminders',
    )
    target_role = models.CharField(max_length=150, default='Software Engineer')
    interview_type = models.CharField(max_length=30, default='technical')
    scheduled_at = models.DateTimeField()
    notes = models.TextField(blank=True)
    email_sent = models.BooleanField(default=False)
    is_completed = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['scheduled_at']

    def __str__(self):
        return f"Reminder ({self.target_role}) for {self.candidate.username} at {self.scheduled_at}"
