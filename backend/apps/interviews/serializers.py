from datetime import timezone as dt_timezone

from django.utils import timezone
from rest_framework import serializers

from apps.accounts.models import Resume

from .models import (
    Answer,
    AssessmentFeedback,
    BehavioralMetrics,
    CommunicationMetrics,
    Interview,
    InterviewAssessment,
    InterviewTranscript,
    Question,
)


class InterviewSerializer(serializers.ModelSerializer):
    candidate_username = serializers.CharField(
        source="candidate.username",
        read_only=True,
    )
    overall_score = serializers.SerializerMethodField()
    rating = serializers.SerializerMethodField()

    def get_overall_score(self, obj):
        assessment = getattr(obj, "assessment", None)
        return assessment.overall_score if assessment else None

    def get_rating(self, obj):
        assessment = getattr(obj, "assessment", None)
        return assessment.rating if assessment else ""

    class Meta:
        model = Interview
        fields = [
            "id",
            "candidate",
            "candidate_username",
            "resume",
            "target_role",
            "domain",
            "interview_type",
            "difficulty",
            "status",
            "total_questions",
            "current_question",
            "created_at",
            "started_at",
            "completed_at",
            "generation_source",
            "paused_at",
            "elapsed_seconds",
            "time_limit_seconds",
            "scheduled_at",
            "recording",
            "overall_score",
            "rating",
        ]

        read_only_fields = [
            "id",
            "candidate",
            "resume",
            "target_role",
            "domain",
            "status",
            "current_question",
            "created_at",
            "started_at",
            "completed_at",
            "generation_source",
            "paused_at",
            "elapsed_seconds",
            "time_limit_seconds",
            "scheduled_at",
            "recording",
            "overall_score",
            "rating",
        ]


class InterviewGenerationSerializer(serializers.Serializer):
    ai_consent = serializers.BooleanField(
        write_only=True,
        required=False,
        default=False,
    )
    resume = serializers.PrimaryKeyRelatedField(
        queryset=Resume.objects.all(),
        required=False,
        allow_null=True,
    )
    target_role = serializers.CharField(max_length=120, default="General")
    domain = serializers.CharField(
        max_length=60,
        required=False,
        default="",
        allow_blank=True,
    )
    time_limit_seconds = serializers.IntegerField(
        required=False,
        allow_null=True,
        min_value=60,
        max_value=7200,
        default=None,
    )
    scheduled_at = serializers.DateTimeField(
        required=False,
        allow_null=True,
        default=None,
    )

    def validate_scheduled_at(self, value):
        return _normalize_future_scheduled_at(value)

    interview_type = serializers.ChoiceField(
        choices=Interview.InterviewType.choices,
    )
    difficulty = serializers.ChoiceField(
        choices=Interview.Difficulty.choices,
        default=Interview.Difficulty.MEDIUM,
    )
    total_questions = serializers.IntegerField(
        default=5,
        min_value=1,
        max_value=10,
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        request = self.context.get("request")
        if request is not None:
            self.fields["resume"].queryset = Resume.objects.filter(
                owner=request.user
            )


def _normalize_future_scheduled_at(value):
    if value is None:
        return None
    if timezone.is_naive(value):
        value = timezone.make_aware(value, timezone.get_current_timezone())
    value = value.astimezone(dt_timezone.utc)
    if value <= timezone.now():
        raise serializers.ValidationError("Scheduled time must be in the future.")
    return value


class InterviewRescheduleSerializer(serializers.Serializer):
    scheduled_at = serializers.DateTimeField(required=True, allow_null=True)

    def validate_scheduled_at(self, value):
        return _normalize_future_scheduled_at(value)


class AnswerSerializer(serializers.ModelSerializer):
    class Meta:
        model = Answer
        fields = [
            "id",
            "question",
            "answer_text",
            "submitted_at",
            "evaluation",
            "evaluation_source",
        ]

        read_only_fields = [
            "id",
            "question",
            "submitted_at",
            "evaluation",
            "evaluation_source",
        ]

    def validate_answer_text(self, value):
        answer = value.strip()
        if not answer:
            raise serializers.ValidationError(
                "Enter an answer before submitting."
            )
        return answer


class QuestionSerializer(serializers.ModelSerializer):
    answer = serializers.SerializerMethodField()

    class Meta:
        model = Question
        fields = [
            "id",
            "interview",
            "question_text",
            "category",
            "topic",
            "question_style",
            "difficulty",
            "question_type",
            "expected_criteria",
            "order",
            "created_at",
            "answer",
        ]

        read_only_fields = [
            "id",
            "interview",
            "question_style",
            "created_at",
            "answer",
        ]

    def get_answer(self, question):
        if not hasattr(question, "answer"):
            return None
        return AnswerSerializer(question.answer).data


class InterviewTranscriptSerializer(serializers.ModelSerializer):
    class Meta:
        model = InterviewTranscript
        fields = [
            "id",
            "interview",
            "answer",
            "text",
            "language",
            "status",
            "provider",
            "error_message",
            "duration_seconds",
            "segments",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class CommunicationMetricsSerializer(serializers.ModelSerializer):
    class Meta:
        model = CommunicationMetrics
        fields = "__all__"
        read_only_fields = [
            "id",
            "answer",
            "created_at",
            "updated_at",
        ]


class BehavioralMetricsSerializer(serializers.ModelSerializer):
    class Meta:
        model = BehavioralMetrics
        fields = "__all__"
        read_only_fields = [
            "id",
            "interview",
            "created_at",
            "updated_at",
        ]


class BehavioralTelemetrySerializer(serializers.Serializer):
    face_visible_percentage = serializers.FloatField(min_value=0, max_value=100)
    eye_contact_percentage = serializers.FloatField(
        min_value=0,
        max_value=100,
        required=False,
        allow_null=True,
        default=None,
    )
    facial_engagement_percentage = serializers.FloatField(
        min_value=0,
        max_value=100,
    )
    attention_percentage = serializers.FloatField(min_value=0, max_value=100)
    face_detected_samples = serializers.IntegerField(min_value=0)
    multiple_face_samples = serializers.IntegerField(min_value=0)
    poor_lighting_samples = serializers.IntegerField(min_value=0)
    response_hesitation_seconds = serializers.FloatField(
        min_value=0,
        required=False,
        allow_null=True,
    )
    tracking_status = serializers.CharField(
        max_length=30,
        required=False,
        default="AVAILABLE",
    )
    observations = serializers.JSONField(required=False, default=dict)


class InterviewAssessmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = InterviewAssessment
        fields = "__all__"
        read_only_fields = [
            "id",
            "interview",
            "created_at",
            "updated_at",
        ]


class AssessmentFeedbackSerializer(serializers.ModelSerializer):
    class Meta:
        model = AssessmentFeedback
        fields = "__all__"
        read_only_fields = [
            "id",
            "interview",
            "created_at",
            "updated_at",
        ]


class InterviewAssessmentDetailSerializer(serializers.Serializer):
    transcript = InterviewTranscriptSerializer(read_only=True)
    communication_metrics = CommunicationMetricsSerializer(
        many=True,
        read_only=True,
    )
    behavioral_metrics = BehavioralMetricsSerializer(read_only=True)
    assessment = InterviewAssessmentSerializer(read_only=True)
    feedback = AssessmentFeedbackSerializer(read_only=True)