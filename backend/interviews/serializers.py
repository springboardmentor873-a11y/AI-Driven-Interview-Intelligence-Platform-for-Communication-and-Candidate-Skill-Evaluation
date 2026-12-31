from rest_framework import serializers
from .models import InterviewSession, InterviewQuestion, InterviewEvaluation, InterviewTemplate


class InterviewTemplateSerializer(serializers.ModelSerializer):
    created_by_username = serializers.CharField(source='created_by.username', read_only=True)

    class Meta:
        model = InterviewTemplate
        fields = [
            'id',
            'title',
            'target_role',
            'interview_type',
            'difficulty',
            'total_questions',
            'time_limit_per_question',
            'focus_skills',
            'description',
            'is_active',
            'created_by_username',
            'created_at',
        ]
        read_only_fields = ['id', 'created_by_username', 'created_at']


def _clean_monitoring_metrics(raw):
    if not isinstance(raw, dict):
        return {}
    return {k: v for k, v in raw.items() if not k.startswith('_')}


class InterviewEvaluationSerializer(serializers.ModelSerializer):
    class Meta:
        model = InterviewEvaluation
        fields = [
            'id',
            'communication_score',
            'confidence_score',
            'technical_relevance_score',
            'professionalism_score',
            'overall_score',
            'performance_rating',
            'communication_breakdown',
            'confidence_breakdown',
            'technical_breakdown',
            'professionalism_breakdown',
            'executive_summary',
            'strengths',
            'weaknesses',
            'improvement_suggestions',
            'practice_recommendations',
            'learning_resources',
            'evaluated_at',
        ]


class InterviewQuestionSerializer(serializers.ModelSerializer):
    class Meta:
        model = InterviewQuestion
        fields = [
            'id',
            'order',
            'question_text',
            'question_type',
            'difficulty',
            'expected_answer_points',
            'candidate_answer',
            'transcript',
            'audio_file',
            'video_file',
            'speech_analysis',
            'question_evaluation',
            'time_taken_seconds',
            'status',
            'answered_at',
        ]
        read_only_fields = [
            'order',
            'question_text',
            'question_type',
            'difficulty',
            'expected_answer_points',
            'answered_at',
        ]


class InterviewSessionListSerializer(serializers.ModelSerializer):
    question_count = serializers.IntegerField(source='questions.count', read_only=True)
    answered_count = serializers.SerializerMethodField()
    overall_score = serializers.SerializerMethodField()
    performance_rating = serializers.SerializerMethodField()

    class Meta:
        model = InterviewSession
        fields = [
            'id',
            'target_role',
            'interview_type',
            'difficulty',
            'status',
            'total_questions',
            'question_count',
            'answered_count',
            'overall_score',
            'performance_rating',
            'created_at',
            'started_at',
            'completed_at',
        ]

    def get_answered_count(self, obj):
        return obj.questions.filter(status__in=['answered', 'skipped']).count()

    def get_overall_score(self, obj):
        try:
            return obj.evaluation.overall_score
        except InterviewEvaluation.DoesNotExist:
            return None

    def get_performance_rating(self, obj):
        try:
            return obj.evaluation.performance_rating
        except InterviewEvaluation.DoesNotExist:
            return None


class InterviewSessionDetailSerializer(serializers.ModelSerializer):
    questions = InterviewQuestionSerializer(many=True, read_only=True)
    evaluation = serializers.SerializerMethodField()
    monitoring_metrics = serializers.SerializerMethodField()

    class Meta:
        model = InterviewSession
        fields = [
            'id',
            'target_role',
            'interview_type',
            'difficulty',
            'status',
            'total_questions',
            'time_limit_per_question',
            'current_question_index',
            'recording_file',
            'audio_recording_file',
            'monitoring_metrics',
            'evaluation',
            'questions',
            'created_at',
            'started_at',
            'completed_at',
        ]

    def get_evaluation(self, obj):
        try:
            return InterviewEvaluationSerializer(obj.evaluation).data
        except InterviewEvaluation.DoesNotExist:
            return None

    def get_monitoring_metrics(self, obj):
        return _clean_monitoring_metrics(obj.monitoring_metrics)


class CreateInterviewSessionSerializer(serializers.Serializer):
    resume_id = serializers.IntegerField(required=False, allow_null=True)
    template_id = serializers.IntegerField(required=False, allow_null=True)
    target_role = serializers.CharField(max_length=150, default='Software Engineer')
    interview_type = serializers.ChoiceField(choices=InterviewSession.INTERVIEW_TYPES, default='technical')
    difficulty = serializers.ChoiceField(choices=InterviewSession.DIFFICULTY_LEVELS, default='medium')
    total_questions = serializers.IntegerField(default=5, min_value=1, max_value=15)
    time_limit_per_question = serializers.IntegerField(default=120, min_value=30, max_value=600)


class SubmitAnswerSerializer(serializers.Serializer):
    candidate_answer = serializers.CharField(required=False, allow_blank=True)
    transcript = serializers.CharField(required=False, allow_blank=True)
    time_taken_seconds = serializers.IntegerField(default=0, min_value=0)
    status = serializers.ChoiceField(choices=['answered', 'skipped'], default='answered')
