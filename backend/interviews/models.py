from django.db import models
from django.conf import settings
from resumes.models import Resume


class InterviewTemplate(models.Model):
    """
    Milestone 4: Recruiter-created standardized interview screening templates.
    """
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='interview_templates'
    )
    title = models.CharField(max_length=160)
    target_role = models.CharField(max_length=150)
    interview_type = models.CharField(max_length=30, default='technical')
    difficulty = models.CharField(max_length=20, default='medium')
    total_questions = models.PositiveIntegerField(default=5)
    time_limit_per_question = models.PositiveIntegerField(default=120)
    focus_skills = models.JSONField(default=list, blank=True)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"Template: {self.title} ({self.target_role})"


class InterviewSession(models.Model):
    INTERVIEW_TYPES = [
        ('technical', 'Technical Interview'),
        ('hr', 'HR Interview'),
        ('behavioral', 'Behavioral Interview'),
        ('aptitude', 'Aptitude Interview'),
        ('mixed', 'Comprehensive / Mixed'),
    ]

    DIFFICULTY_LEVELS = [
        ('easy', 'Easy'),
        ('medium', 'Medium'),
        ('hard', 'Hard'),
    ]

    STATUS_CHOICES = [
        ('setup', 'Setup / Ready'),
        ('in_progress', 'In Progress'),
        ('completed', 'Completed'),
        ('cancelled', 'Cancelled'),
    ]

    candidate = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='interview_sessions'
    )
    resume = models.ForeignKey(
        Resume,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='interviews'
    )
    template = models.ForeignKey(
        InterviewTemplate,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='sessions'
    )
    target_role = models.CharField(max_length=150, default='Software Engineer')
    interview_type = models.CharField(max_length=30, choices=INTERVIEW_TYPES, default='technical')
    difficulty = models.CharField(max_length=20, choices=DIFFICULTY_LEVELS, default='medium')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='setup')
    total_questions = models.PositiveIntegerField(default=5)
    time_limit_per_question = models.PositiveIntegerField(
        default=120,
        help_text="Time limit in seconds per question"
    )
    current_question_index = models.PositiveIntegerField(default=0)
    recording_file = models.FileField(upload_to='interviews/recordings/', blank=True, null=True)
    audio_recording_file = models.FileField(upload_to='interviews/audio_sessions/', blank=True, null=True)

    # Milestone 3: Emotion, Eye-Contact & Attention Monitoring Metrics
    monitoring_metrics = models.JSONField(
        default=dict,
        blank=True,
        help_text="Aggregated eye-contact, attention, engagement, emotion distribution & timeline"
    )

    created_at = models.DateTimeField(auto_now_add=True)
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"Interview #{self.id} ({self.target_role} - {self.interview_type}) - {self.candidate.username}"


class InterviewQuestion(models.Model):
    QUESTION_STATUS = [
        ('unanswered', 'Unanswered'),
        ('answering', 'Currently Answering'),
        ('answered', 'Answered'),
        ('skipped', 'Skipped'),
    ]

    session = models.ForeignKey(
        InterviewSession,
        on_delete=models.CASCADE,
        related_name='questions'
    )
    question_text = models.TextField()
    question_type = models.CharField(max_length=30, default='technical')
    difficulty = models.CharField(max_length=20, default='medium')
    order = models.PositiveIntegerField(default=1)
    expected_answer_points = models.JSONField(
        default=list,
        blank=True,
        help_text="Key concepts and rubric points expected in response"
    )

    candidate_answer = models.TextField(blank=True)
    audio_file = models.FileField(upload_to='interviews/question_audio/', blank=True, null=True)
    video_file = models.FileField(upload_to='interviews/question_video/', blank=True, null=True)
    transcript = models.TextField(blank=True)
    speech_analysis = models.JSONField(
        default=dict,
        blank=True,
        help_text="WPM, filler words, grammar score, pronunciation & clarity metrics"
    )
    question_evaluation = models.JSONField(
        default=dict,
        blank=True,
        help_text="AI evaluation scores, matched/missing points, feedback & improved sample"
    )

    time_taken_seconds = models.PositiveIntegerField(default=0)
    status = models.CharField(max_length=20, choices=QUESTION_STATUS, default='unanswered')

    created_at = models.DateTimeField(auto_now_add=True)
    answered_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['order']

    def __str__(self):
        return f"Q{self.order} for Session #{self.session_id}: {self.question_text[:50]}..."


class InterviewEvaluation(models.Model):
    """
    Milestone 3: Complete Multi-Factor Scoring & AI Feedback Assessment Report
    Formula: Overall = Comm * 30% + Conf * 25% + Tech * 30% + Prof * 15%
    """
    RATING_CHOICES = [
        ('Excellent', 'Excellent (90-100)'),
        ('Good', 'Good (75-89)'),
        ('Average', 'Average (60-74)'),
        ('Needs Improvement', 'Needs Improvement (40-59)'),
        ('Poor', 'Poor (< 40)'),
    ]

    session = models.OneToOneField(
        InterviewSession,
        on_delete=models.CASCADE,
        related_name='evaluation'
    )

    communication_score = models.FloatField(default=0.0)
    confidence_score = models.FloatField(default=0.0)
    technical_relevance_score = models.FloatField(default=0.0)
    professionalism_score = models.FloatField(default=0.0)
    overall_score = models.FloatField(default=0.0)
    performance_rating = models.CharField(max_length=30, choices=RATING_CHOICES, default='Average')

    communication_breakdown = models.JSONField(default=dict, blank=True)
    confidence_breakdown = models.JSONField(default=dict, blank=True)
    technical_breakdown = models.JSONField(default=dict, blank=True)
    professionalism_breakdown = models.JSONField(default=dict, blank=True)

    executive_summary = models.TextField(blank=True)
    strengths = models.JSONField(default=list, blank=True)
    weaknesses = models.JSONField(default=list, blank=True)
    improvement_suggestions = models.JSONField(default=list, blank=True)
    practice_recommendations = models.JSONField(default=list, blank=True)
    learning_resources = models.JSONField(default=list, blank=True)

    evaluated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Evaluation for Session #{self.session_id}: {self.overall_score} ({self.performance_rating})"
