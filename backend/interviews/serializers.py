import json
import math

from django.conf import settings
from rest_framework import serializers
from rest_framework.utils.html import is_html_input

from analysis.scoring_config import (
    FILLER_PHRASES,
    MAX_FACE_FRAMES,
    MAX_FACE_METRICS_BYTES,
    PERCENT_MAX,
    RECOGNITION_CONFIDENCE_MAX,
)
from resumes.models import Resume
from .lifecycle import active_question, question_seconds_left, question_status
from .models import Assessment, CATEGORIES, DIFFICULTIES, InterviewQuestion, InterviewSession

MAX_AUDIO_SIZE = 10 * 1024 * 1024   # 10 MB
MAX_TEXT_LENGTH = 10000


class InterviewCreateSerializer(serializers.Serializer):
    """Checks what the candidate chose on the 'new interview' page."""
    category = serializers.ChoiceField(choices=[c for c, _ in CATEGORIES])
    domain = serializers.CharField(max_length=100, required=False, allow_blank=True, default='')
    difficulty = serializers.ChoiceField(choices=[d for d, _ in DIFFICULTIES], default='medium')
    num_questions = serializers.IntegerField(min_value=3, max_value=10, default=5)
    resume = serializers.PrimaryKeyRelatedField(queryset=Resume.objects.none(), required=False, allow_null=True)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        request = self.context.get('request')
        if request is not None:
            # a candidate can only pick their OWN resume
            self.fields['resume'].queryset = Resume.objects.filter(owner=request.user)


class QuestionSerializer(serializers.ModelSerializer):
    """A question as the browser sees it. The marking rubric is NOT included."""
    answered = serializers.SerializerMethodField()
    answer_text = serializers.SerializerMethodField()
    has_audio = serializers.SerializerMethodField()
    answer_duration_seconds = serializers.SerializerMethodField()
    status = serializers.SerializerMethodField()
    seconds_left = serializers.SerializerMethodField()

    class Meta:
        model = InterviewQuestion
        fields = (
            'id', 'order_no', 'question_text', 'category', 'answered', 'answer_text', 'has_audio',
            'answer_duration_seconds', 'status', 'seconds_left',
        )
        read_only_fields = fields

    def _answer(self, obj):
        return getattr(obj, 'answer', None)

    def get_answered(self, obj):
        return self._answer(obj) is not None

    def get_answer_text(self, obj):
        answer = self._answer(obj)
        return answer.text_answer if answer else ''

    def get_has_audio(self, obj):
        answer = self._answer(obj)
        return bool(answer and answer.audio_file)

    def get_answer_duration_seconds(self, obj):
        # How long the candidate actually spent on this question, for the summary screen.
        answer = self._answer(obj)
        return answer.duration_seconds if answer else None

    def get_status(self, obj):
        return question_status(obj)

    def get_seconds_left(self, obj):
        return question_seconds_left(obj)


class InterviewListSerializer(serializers.ModelSerializer):
    answered_count = serializers.IntegerField(read_only=True)
    resume_name = serializers.CharField(source='resume.original_name', read_only=True, default='')
    assessment_summary = serializers.SerializerMethodField()
    question_seconds = serializers.SerializerMethodField()
    active_question_id = serializers.SerializerMethodField()

    class Meta:
        model = InterviewSession
        fields = (
            'id', 'category', 'domain', 'difficulty', 'status', 'num_questions', 'time_limit_minutes',
            'question_source', 'resume', 'resume_name', 'answered_count', 'assessment_summary',
            'question_seconds', 'active_question_id',
            'started_at', 'ended_at', 'created_at',
        )
        read_only_fields = fields

    def get_question_seconds(self, obj):
        return settings.INTERVIEW_QUESTION_SECONDS

    def get_assessment_summary(self, obj):
        if obj.status != InterviewSession.Status.ASSESSED:
            return None
        assessment = getattr(obj, 'assessment', None)
        if assessment is None or assessment.status != Assessment.Status.READY:
            return None
        return {'overall_score': assessment.overall_score, 'rating': assessment.rating}

    def get_active_question_id(self, obj):
        if obj.status != InterviewSession.Status.IN_PROGRESS:
            return None
        question = active_question(obj)
        return question.pk if question else None


class InterviewDetailSerializer(InterviewListSerializer):
    questions = QuestionSerializer(many=True, read_only=True)
    answered_count = serializers.SerializerMethodField()
    filler_phrases = serializers.SerializerMethodField()

    class Meta(InterviewListSerializer.Meta):
        fields = InterviewListSerializer.Meta.fields + ('questions', 'filler_phrases')
        read_only_fields = fields

    def get_answered_count(self, obj):
        return sum(1 for q in obj.questions.all() if getattr(q, 'answer', None) is not None)

    def get_filler_phrases(self, obj):
        return list(FILLER_PHRASES)


class AssessmentSerializer(serializers.ModelSerializer):
    interview_id = serializers.IntegerField(source='session_id', read_only=True)

    class Meta:
        model = Assessment
        fields = (
            'id', 'interview_id', 'status', 'communication', 'confidence_indicator', 'technical_relevance',
            'professionalism', 'overall_score', 'details', 'rating', 'score_version', 'ai_model', 'ai_used',
            'vision_used', 'feedback', 'disclaimer', 'created_at',
        )
        read_only_fields = fields

    def to_representation(self, instance):
        data = super().to_representation(instance)
        if instance.status != Assessment.Status.READY:
            return {name: data[name] for name in ('id', 'interview_id', 'status', 'disclaimer')}
        return data


# Start of a file for each audio format a browser may record.
def _looks_like_audio(header):
    return (
        header.startswith(b'\x1a\x45\xdf\xa3')      # webm / matroska
        or header.startswith(b'OggS')                # ogg
        or header.startswith(b'RIFF')                # wav
        or header.startswith(b'ID3')                 # mp3
        or header.startswith(b'fLaC')                # flac
        or header[4:8] == b'ftyp'                    # mp4 / m4a
        or header[:2] in (b'\xff\xfb', b'\xff\xf3', b'\xff\xf2')   # mp3 without tag
    )


class BrowserNumberField(serializers.FloatField):
    def get_value(self, dictionary):
        value = super().get_value(dictionary)
        if is_html_input(dictionary) and isinstance(value, str):
            # Multipart form values arrive as strings. JSON values must already be numbers.
            try:
                return json.loads(value)
            except ValueError:
                pass
        return value

    def to_internal_value(self, data):
        if type(data) not in (int, float):
            self.fail('invalid')
        try:
            value = super().to_internal_value(data)
        except OverflowError:
            self.fail('invalid')
        if not math.isfinite(value):
            self.fail('invalid')
        return value


class FaceSummaryField(serializers.JSONField):
    percentage_fields = ('face_visible_percent', 'eye_contact_percent', 'engagement_score')
    default_error_messages = {
        'size': 'Face metrics must be at most {max_bytes} bytes.',
        'object': 'Face metrics must be an object.',
        'frames': 'Frames analysed must be an integer from 1 to {max_frames}.',
        'percentage': '{field} must be a number from 0 to {max_percent}.',
    }

    def to_internal_value(self, data):
        if getattr(data, 'is_json_string', False) and len(data.encode()) > MAX_FACE_METRICS_BYTES:
            self.fail('size', max_bytes=MAX_FACE_METRICS_BYTES)
        data = super().to_internal_value(data)
        if not isinstance(data, dict):
            self.fail('object')
        if len(json.dumps(data, ensure_ascii=True).encode()) > MAX_FACE_METRICS_BYTES:
            self.fail('size', max_bytes=MAX_FACE_METRICS_BYTES)

        if not any(key in data for key in ('frames_analysed', *self.percentage_fields)):
            return {}
        frames = data.get('frames_analysed')
        if type(frames) is not int or not 1 <= frames <= MAX_FACE_FRAMES:
            self.fail('frames', max_frames=MAX_FACE_FRAMES)
        summary = {'frames_analysed': frames}
        for key in self.percentage_fields:
            value = data.get(key)
            if type(value) not in (int, float) or not 0 <= value <= PERCENT_MAX:
                self.fail('percentage', field=key, max_percent=PERCENT_MAX)
            summary[key] = value
        return summary


class AnswerInputSerializer(serializers.Serializer):
    """Accept optional browser signals alongside the server-timed answer."""
    question_id = serializers.IntegerField()
    text_answer = serializers.CharField(max_length=MAX_TEXT_LENGTH, required=False, allow_blank=True, default='')
    audio_file = serializers.FileField(required=False, allow_null=True)
    first_word_delay_seconds = BrowserNumberField(required=False, allow_null=True, min_value=0)
    speaking_seconds = BrowserNumberField(required=False, allow_null=True, min_value=0)
    recognition_confidence = BrowserNumberField(
        required=False, allow_null=True, min_value=0, max_value=RECOGNITION_CONFIDENCE_MAX,
    )
    face_metrics = FaceSummaryField(required=False)

    def validate_audio_file(self, f):
        if f is None:
            return f
        if f.size > MAX_AUDIO_SIZE:
            raise serializers.ValidationError('Audio is larger than 10 MB.')
        content_type = (f.content_type or '').split(';')[0].strip().lower()
        if not (content_type.startswith('audio/') or content_type == 'video/webm'):
            raise serializers.ValidationError('Only audio recordings are allowed.')
        header = f.read(12)
        f.seek(0)
        if not _looks_like_audio(header):
            raise serializers.ValidationError('This file is not a real audio recording.')
        return f

    def validate(self, data):
        if not data.get('text_answer', '').strip() and not data.get('audio_file'):
            raise serializers.ValidationError('Write an answer or record one.')
        for name in ('first_word_delay_seconds', 'speaking_seconds'):
            value = data.get(name)
            if value is not None and value > settings.INTERVIEW_QUESTION_SECONDS:
                raise serializers.ValidationError({name: f'Use at most {settings.INTERVIEW_QUESTION_SECONDS} seconds.'})
        return data
