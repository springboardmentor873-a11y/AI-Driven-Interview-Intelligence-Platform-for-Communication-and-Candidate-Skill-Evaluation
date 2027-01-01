from django.conf import settings
from django.db import models
from django.db.models.signals import post_delete
from django.dispatch import receiver


class Interview(models.Model):
    class InterviewType(models.TextChoices):
        TECHNICAL = "TECHNICAL", "Technical"
        HR = "HR", "HR"
        BEHAVIORAL = "BEHAVIORAL", "Behavioral"
        APTITUDE = "APTITUDE", "Aptitude"

    class Difficulty(models.TextChoices):
        EASY = "EASY", "Easy"
        MEDIUM = "MEDIUM", "Medium"
        HARD = "HARD", "Hard"

    class Status(models.TextChoices):
        CREATED = "CREATED", "Created"
        IN_PROGRESS = "IN_PROGRESS", "In Progress"
        PAUSED = "PAUSED", "Paused"
        COMPLETED = "COMPLETED", "Completed"
        ABANDONED = "ABANDONED", "Abandoned"

    candidate = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="interviews",
    )

    resume = models.ForeignKey(
        "accounts.Resume",
        on_delete=models.SET_NULL,
        related_name="interviews",
        null=True,
        blank=True,
    )

    target_role = models.CharField(max_length=120, default="General")

    interview_type = models.CharField(
        max_length=20,
        choices=InterviewType.choices,
    )

    difficulty = models.CharField(
        max_length=10,
        choices=Difficulty.choices,
        default=Difficulty.MEDIUM,
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.CREATED,
    )

    total_questions = models.PositiveIntegerField(default=5)

    current_question = models.PositiveIntegerField(default=0)

    generation_source = models.CharField(max_length=16, blank=True, default="")

    domain = models.CharField(max_length=60, blank=True, default="")

    time_limit_seconds = models.PositiveIntegerField(
        null=True,
        blank=True,
        help_text="Optional time limit in seconds. Null means no limit.",
    )

    created_at = models.DateTimeField(auto_now_add=True)

    started_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    completed_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    paused_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    scheduled_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="Optional scheduled UTC start time for upcoming interview reminders.",
    )

    elapsed_seconds = models.PositiveIntegerField(default=0)

    recording = models.FileField(
        upload_to="interviews/",
        null=True,
        blank=True,
    )

    def __str__(self):
        return (
            f"{self.candidate.username} - "
            f"{self.get_interview_type_display()}"
        )


class Question(models.Model):
    class Style(models.TextChoices):
        CONCEPTUAL = "CONCEPTUAL", "Conceptual"
        PRACTICAL = "PRACTICAL", "Practical"
        SCENARIO = "SCENARIO", "Scenario"
        PROBLEM_SOLVING = "PROBLEM_SOLVING", "Problem Solving"

    interview = models.ForeignKey(
        Interview,
        on_delete=models.CASCADE,
        related_name="questions",
    )

    question_text = models.TextField()

    category = models.CharField(
        max_length=100,
        blank=True,
    )

    topic = models.CharField(max_length=100, blank=True)

    question_style = models.CharField(
        max_length=20,
        choices=Style.choices,
        default=Style.CONCEPTUAL,
    )

    relevance_explanation = models.TextField(blank=True, default="")

    difficulty = models.CharField(
        max_length=10,
        choices=Interview.Difficulty.choices,
        default=Interview.Difficulty.MEDIUM,
    )

    question_type = models.CharField(
        max_length=20,
        choices=[
            ("TECHNICAL", "Technical"),
            ("PRACTICAL", "Practical"),
        ],
        default="TECHNICAL",
    )

    expected_criteria = models.JSONField(blank=True, default=list)

    order = models.PositiveIntegerField()

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["order"]
        unique_together = ["interview", "order"]

    def __str__(self):
        return f"Question {self.order}: {self.question_text[:50]}"


class Answer(models.Model):
    question = models.OneToOneField(
        Question,
        on_delete=models.CASCADE,
        related_name="answer",
    )

    answer_text = models.TextField(blank=True)

    evaluation = models.JSONField(blank=True, null=True)

    evaluation_source = models.CharField(max_length=16, blank=True, default="")

    submitted_at = models.DateTimeField(
        auto_now_add=True,
    )


class InterviewTranscript(models.Model):
    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        COMPLETED = "COMPLETED", "Completed"
        FAILED = "FAILED", "Failed"
        UNAVAILABLE = "UNAVAILABLE", "Unavailable"

    interview = models.ForeignKey(
        Interview,
        on_delete=models.CASCADE,
        related_name="transcripts",
    )
    answer = models.OneToOneField(
        Answer,
        on_delete=models.CASCADE,
        related_name="transcript",
        null=True,
        blank=True,
    )
    text = models.TextField(blank=True, default="")
    language = models.CharField(max_length=20, blank=True, default="")
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
    )
    provider = models.CharField(max_length=40, blank=True, default="")
    error_message = models.TextField(blank=True, default="")
    duration_seconds = models.FloatField(null=True, blank=True)
    segments = models.JSONField(blank=True, default=list)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]


class CommunicationMetrics(models.Model):
    answer = models.OneToOneField(
        Answer,
        on_delete=models.CASCADE,
        related_name="communication_metrics",
    )
    word_count = models.PositiveIntegerField(default=0)
    words_per_minute = models.FloatField(null=True, blank=True)
    filler_word_count = models.PositiveIntegerField(default=0)
    filler_word_rate = models.FloatField(default=0)
    grammar_issue_count = models.PositiveIntegerField(default=0)
    response_completeness = models.FloatField(null=True, blank=True)
    speech_clarity = models.FloatField(null=True, blank=True)
    pronunciation_supported = models.BooleanField(default=False)
    pronunciation_score = models.FloatField(null=True, blank=True)
    response_duration_seconds = models.FloatField(null=True, blank=True)
    metrics = models.JSONField(blank=True, default=dict)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)


class BehavioralMetrics(models.Model):
    interview = models.OneToOneField(
        Interview,
        on_delete=models.CASCADE,
        related_name="behavioral_metrics",
    )
    face_visible_percentage = models.FloatField(null=True, blank=True)
    eye_contact_percentage = models.FloatField(null=True, blank=True)
    facial_engagement_percentage = models.FloatField(null=True, blank=True)
    attention_percentage = models.FloatField(null=True, blank=True)
    face_detected_samples = models.PositiveIntegerField(default=0)
    multiple_face_samples = models.PositiveIntegerField(default=0)
    poor_lighting_samples = models.PositiveIntegerField(default=0)
    response_hesitation_seconds = models.FloatField(null=True, blank=True)
    tracking_status = models.CharField(max_length=30, default="UNAVAILABLE")
    observations = models.JSONField(blank=True, default=dict)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)


class InterviewAssessment(models.Model):
    interview = models.OneToOneField(
        Interview,
        on_delete=models.CASCADE,
        related_name="assessment",
    )
    communication_score = models.FloatField(null=True, blank=True)
    confidence_score = models.FloatField(null=True, blank=True)
    technical_score = models.FloatField(null=True, blank=True)
    professionalism_score = models.FloatField(null=True, blank=True)
    overall_score = models.FloatField(null=True, blank=True)
    rating = models.CharField(max_length=30, blank=True, default="")
    missing_data = models.JSONField(blank=True, default=list)
    category_details = models.JSONField(blank=True, default=dict)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)


class AssessmentFeedback(models.Model):
    interview = models.OneToOneField(
        Interview,
        on_delete=models.CASCADE,
        related_name="assessment_feedback",
    )
    strengths = models.JSONField(blank=True, default=list)
    weaknesses = models.JSONField(blank=True, default=list)
    communication_suggestions = models.JSONField(blank=True, default=list)
    technical_suggestions = models.JSONField(blank=True, default=list)
    confidence_recommendations = models.JSONField(blank=True, default=list)
    practice_recommendations = models.JSONField(blank=True, default=list)
    learning_resources = models.JSONField(blank=True, default=list)
    source = models.CharField(max_length=16, blank=True, default="deterministic")
    is_preliminary = models.BooleanField(default=True)
    disclaimer = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Assessment feedback for Interview {self.interview_id}"


class Notification(models.Model):
    class Category(models.TextChoices):
        INTERVIEW = "INTERVIEW", "Interview"
        ASSESSMENT = "ASSESSMENT", "Assessment"
        ALERT = "ALERT", "Alert"

    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notifications",
    )
    interview = models.ForeignKey(
        Interview,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="notifications",
    )
    title = models.CharField(max_length=160)
    message = models.TextField()
    category = models.CharField(
        max_length=20,
        choices=Category.choices,
        default=Category.INTERVIEW,
    )
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Notification({self.recipient_id}): {self.title}"


class InterviewTemplate(models.Model):
    name = models.CharField(max_length=120)
    description = models.TextField(blank=True, default="")
    interview_type = models.CharField(
        max_length=20,
        choices=Interview.InterviewType.choices,
        default=Interview.InterviewType.TECHNICAL,
    )
    difficulty = models.CharField(
        max_length=10,
        choices=Interview.Difficulty.choices,
        default=Interview.Difficulty.MEDIUM,
    )
    total_questions = models.PositiveSmallIntegerField(default=5)
    time_limit_seconds = models.PositiveIntegerField(null=True, blank=True, default=900)
    domain = models.CharField(max_length=60, blank=True, default="")
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_templates",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.name


class PlatformSettings(models.Model):
    """Singleton configurable platform and AI generation/assessment settings (no secrets stored)."""

    ai_provider = models.CharField(max_length=32, default="gemini")
    gemini_model = models.CharField(max_length=64, default="gemini-2.5-flash")
    allow_ai_fallback = models.BooleanField(default=True)
    default_question_count = models.PositiveSmallIntegerField(default=5)
    default_time_limit_seconds = models.PositiveIntegerField(default=900)
    max_recording_mb = models.PositiveSmallIntegerField(default=250)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="updated_platform_settings",
    )
    updated_at = models.DateTimeField(auto_now=True)

    @classmethod
    def get_solo(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj


class ActivityLog(models.Model):
    """Audit trail of important platform, authentication, and administrative events."""

    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="activity_logs",
    )
    action = models.CharField(max_length=80)
    target = models.CharField(max_length=120, blank=True, default="")
    details = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.action} ({self.target})"


@receiver(post_delete, sender=Interview)
def delete_interview_recording(sender, instance, **kwargs):
    if instance.recording:
        instance.recording.delete(save=False)


class TaskStatus(models.Model):
    class State(models.TextChoices):
        PENDING = "PENDING", "Pending"
        PROCESSING = "PROCESSING", "Processing"
        COMPLETED = "COMPLETED", "Completed"
        FAILED = "FAILED", "Failed"

    class TaskType(models.TextChoices):
        TRANSCRIPTION = "TRANSCRIPTION", "Speech Transcription"
        VIDEO_ANALYSIS = "VIDEO_ANALYSIS", "MediaPipe Video Analysis"

    interview = models.ForeignKey(
        Interview,
        on_delete=models.CASCADE,
        related_name="background_tasks",
    )
    task_id = models.CharField(max_length=255, unique=True, db_index=True)
    task_type = models.CharField(max_length=24, choices=TaskType.choices)
    status = models.CharField(
        max_length=16,
        choices=State.choices,
        default=State.PENDING,
        db_index=True,
    )
    error_message = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["interview", "task_type", "-created_at"]),
        ]

    def __str__(self):
        return f"{self.task_type} {self.task_id} ({self.status})"
