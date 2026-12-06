import re
from pathlib import Path

import logging

from django.db import IntegrityError, transaction
from django.http import FileResponse, HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import generics
from rest_framework.permissions import IsAuthenticated
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import User
from apps.accounts.permissions import IsCandidate, IsRecruiterOrAdmin
from apps.accounts.services import ResumeParseError, extract_skills_for_resume
from apps.ai_services import (
    AIServiceError,
    AIServiceUnavailable,
    evaluate_interview_answer,
    generate_interview_questions,
)
from .domains import DOMAIN_PROFILES
from .assessment_service import analyze_communication, recompute_assessment
from .models import (
    Answer,
    BehavioralMetrics,
    CommunicationMetrics,
    Interview,
    InterviewTranscript,
    Question,
)
from .serializers import (
    AnswerSerializer,
    BehavioralMetricsSerializer,
    BehavioralTelemetrySerializer,
    InterviewAssessmentSerializer,
    InterviewTranscriptSerializer,
    InterviewGenerationSerializer,
    InterviewSerializer,
    QuestionSerializer,
)
from .templates_service import INTERVIEW_TEMPLATES

logger = logging.getLogger(__name__)

_RECORDING_EXTENSIONS = {
    "video/webm": ".webm",
    "audio/webm": ".webm",
    "video/mp4": ".mp4",
    "audio/mp4": ".mp4",
    "video/quicktime": ".mov",
    "audio/quicktime": ".mov",
    "audio/wav": ".wav",
    "audio/x-wav": ".wav",
    "audio/ogg": ".ogg",
    "video/ogg": ".ogg",
    "audio/mpeg": ".mp3",
    "audio/mp3": ".mp3",
}

_RECORDING_CONTENT_TYPES = {
    ".webm": "video/webm",
    ".mp4": "video/mp4",
    ".mov": "video/quicktime",
    ".wav": "audio/wav",
    ".ogg": "audio/ogg",
    ".mp3": "audio/mpeg",
}


def _elapsed_seconds(value):
    if value is None:
        return None
    try:
        return max(0, int(value))
    except (TypeError, ValueError):
        raise ValidationError(
            {"elapsed_seconds": "Elapsed seconds must be a non-negative integer."}
        )


def _has_supported_recording_signature(recording, content_type):
    header = recording.read(12)
    recording.seek(0)
    if content_type in {"video/webm", "audio/webm"}:
        return header.startswith(b"\x1a\x45\xdf\xa3")
    if content_type in {
        "video/mp4",
        "audio/mp4",
        "video/quicktime",
        "audio/quicktime",
    }:
        return len(header) >= 8 and header[4:8] == b"ftyp"
    if content_type in {"audio/wav", "audio/x-wav"}:
        return header.startswith(b"RIFF") and header[8:12] == b"WAVE"
    if content_type in {"audio/ogg", "video/ogg"}:
        return header.startswith(b"OggS")
    if content_type in {"audio/mpeg", "audio/mp3"}:
        return header.startswith(b"ID3") or (
            len(header) >= 2
            and header[0] == 0xFF
            and header[1] & 0xE0 == 0xE0
        )
    return False


class InterviewListCreateView(generics.ListCreateAPIView):
    serializer_class = InterviewSerializer
    permission_classes = [IsCandidate]

    def get_queryset(self):
        return Interview.objects.filter(
            candidate=self.request.user
        ).order_by("-created_at")

    def perform_create(self, serializer):
        serializer.save(candidate=self.request.user)


class GenerateInterviewView(APIView):
    permission_classes = [IsCandidate]

    def post(self, request):
        serializer = InterviewGenerationSerializer(
            data=request.data,
            context={"request": request},
        )
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        ai_consent = data["ai_consent"]
        resume = data.get("resume")

        profile = {
            "skills": [],
            "experience": [],
            "projects": [],
        }
        if resume:
            profile = {
                "skills": resume.extracted_skills,
                "experience": resume.extracted_experience,
                "projects": resume.extracted_projects,
            }
        if resume and resume.skills_extracted_at is None:
            try:
                profile_result = extract_skills_for_resume(
                    resume,
                    local_only=not ai_consent,
                )
                profile = profile_result.data
            except ResumeParseError as exc:
                raise ValidationError({"resume": str(exc)}) from exc
            except AIServiceError as exc:
                raise AIServiceUnavailable(str(exc)) from exc

        skills = profile["skills"]
        domain = data.get("domain", "")
        time_limit_seconds = data.get("time_limit_seconds")

        # If a recognized domain is provided, ensure domain-critical skills are prioritized
        if domain and domain in DOMAIN_PROFILES:
            domain_skills = DOMAIN_PROFILES[domain]["primary_skills"]
            skills = list(dict.fromkeys(skills + [s for s in domain_skills if s not in skills]))

        experience = profile["experience"] if ai_consent else []
        projects = profile["projects"] if ai_consent else []
        previous_questions = list(
            Question.objects.filter(interview__candidate=request.user)
            .order_by("-created_at")
            .values_list("question_text", flat=True)[:50]
        )
        previous_topics = list(
            Question.objects.filter(interview__candidate=request.user)
            .order_by("-created_at")
            .values_list("topic", flat=True)[:50]
        )
        try:
            generation_result = generate_interview_questions(
                target_role=data["target_role"],
                interview_type=data["interview_type"],
                difficulty=data["difficulty"],
                skills=skills,
                question_count=data["total_questions"],
                previous_questions=previous_questions,
                previous_topics=previous_topics,
                experience=experience,
                projects=projects,
                local_only=not ai_consent,
            )
        except AIServiceError as exc:
            raise AIServiceUnavailable(str(exc)) from exc

        difficulty_values = {
            "BEGINNER": Interview.Difficulty.EASY,
            "INTERMEDIATE": Interview.Difficulty.MEDIUM,
            "ADVANCED": Interview.Difficulty.HARD,
        }
        with transaction.atomic():
            interview = Interview.objects.create(
                candidate=request.user,
                resume=resume,
                target_role=data["target_role"],
                domain=domain,
                time_limit_seconds=time_limit_seconds,
                interview_type=data["interview_type"],
                difficulty=data["difficulty"],
                total_questions=data["total_questions"],
                generation_source=generation_result.source,
            )
            Question.objects.bulk_create(
                [
                    Question(
                        interview=interview,
                        question_text=question["question_text"],
                        category=question["category"],
                        topic=question["topic"],
                        question_style=question["question_style"],
                        relevance_explanation=question[
                            "relevance_explanation"
                        ],
                        difficulty=difficulty_values[question["difficulty"]],
                        question_type=question["question_type"],
                        expected_criteria=question["expected_criteria"],
                        order=order,
                    )
                    for order, question in enumerate(
                        generation_result.data,
                        start=1,
                    )
                ]
            )
        return Response(
            InterviewSerializer(interview).data,
            status=201,
        )


class InterviewDetailView(generics.RetrieveDestroyAPIView):
    serializer_class = InterviewSerializer
    permission_classes = [IsCandidate]

    def get_queryset(self):
        return Interview.objects.filter(
            candidate=self.request.user
        )


class StartInterviewView(APIView):
    permission_classes = [IsCandidate]

    def post(self, request, pk):
        interview = get_object_or_404(
            Interview,
            pk=pk,
            candidate=request.user,
        )
        if interview.status == Interview.Status.COMPLETED:
            raise ValidationError("This interview has already been completed.")

        if interview.time_limit_seconds and interview.started_at:
            elapsed = (timezone.now() - interview.started_at).total_seconds()
            if elapsed > (interview.time_limit_seconds + 30):
                interview.status = Interview.Status.COMPLETED
                interview.completed_at = timezone.now()
                interview.save(update_fields=["status", "completed_at"])
                raise ValidationError(
                    "The time limit for this interview session has expired."
                )
        if interview.status in (
            Interview.Status.PAUSED,
            Interview.Status.ABANDONED,
        ):
            raise ValidationError("This interview is not accepting answers.")
        if interview.status == Interview.Status.ABANDONED:
            raise ValidationError("This interview has been abandoned.")
        if interview.status == Interview.Status.PAUSED:
            raise ValidationError("Resume this interview instead of starting it.")
        if not interview.questions.exists():
            raise ValidationError("This interview has no questions.")

        update_fields = []
        if interview.status == Interview.Status.CREATED:
            interview.status = Interview.Status.IN_PROGRESS
            update_fields.append("status")
        if interview.started_at is None:
            interview.started_at = timezone.now()
            update_fields.append("started_at")
        if update_fields:
            interview.save(update_fields=update_fields)

        return Response(InterviewSerializer(interview).data)


class PauseInterviewView(APIView):
    permission_classes = [IsCandidate]

    def post(self, request, pk):
        interview = get_object_or_404(
            Interview,
            pk=pk,
            candidate=request.user,
        )
        if interview.status != Interview.Status.IN_PROGRESS:
            raise ValidationError("Only an in-progress interview can be paused.")
        elapsed_seconds = _elapsed_seconds(request.data.get("elapsed_seconds"))
        if elapsed_seconds is not None:
            interview.elapsed_seconds = max(
                interview.elapsed_seconds,
                int(elapsed_seconds),
            )
        interview.status = Interview.Status.PAUSED
        interview.paused_at = timezone.now()
        interview.save(
            update_fields=["status", "paused_at", "elapsed_seconds"]
        )
        return Response(InterviewSerializer(interview).data)


class ResumeInterviewView(APIView):
    permission_classes = [IsCandidate]

    def post(self, request, pk):
        interview = get_object_or_404(
            Interview,
            pk=pk,
            candidate=request.user,
        )
        if interview.status != Interview.Status.PAUSED:
            raise ValidationError("Only a paused interview can be resumed.")
        interview.status = Interview.Status.IN_PROGRESS
        interview.paused_at = None
        interview.save(update_fields=["status", "paused_at"])
        return Response(InterviewSerializer(interview).data)


class AbandonInterviewView(APIView):
    permission_classes = [IsCandidate]

    def post(self, request, pk):
        interview = get_object_or_404(
            Interview,
            pk=pk,
            candidate=request.user,
        )
        if interview.status in (
            Interview.Status.COMPLETED,
            Interview.Status.ABANDONED,
        ):
            raise ValidationError("This interview is already finished.")
        elapsed_seconds = _elapsed_seconds(request.data.get("elapsed_seconds"))
        if elapsed_seconds is not None:
            interview.elapsed_seconds = max(
                interview.elapsed_seconds,
                int(elapsed_seconds),
            )
        interview.status = Interview.Status.ABANDONED
        interview.completed_at = timezone.now()
        interview.save(
            update_fields=["status", "completed_at", "elapsed_seconds"]
        )
        return Response(InterviewSerializer(interview).data)


class InterviewRecordingView(APIView):
    permission_classes = [IsCandidate]

    def post(self, request, pk):
        interview = get_object_or_404(
            Interview,
            pk=pk,
            candidate=request.user,
        )
        recording = request.FILES.get("recording")
        if recording is None:
            raise ValidationError({"recording": "Choose a recording to upload."})
        if recording.size > 100 * 1024 * 1024:
            raise ValidationError(
                {"recording": "Recording files must be 100 MB or smaller."}
            )
        if recording.size == 0:
            raise ValidationError({"recording": "Recording files cannot be empty."})
        content_type = (
            (recording.content_type or "").split(";", 1)[0].strip().lower()
        )
        if not _has_supported_recording_signature(recording, content_type):
            raise ValidationError(
                {
                    "recording": (
                        "The upload must contain a supported audio or video "
                        "recording."
                    )
                }
            )
        extension = _RECORDING_EXTENSIONS[content_type]
        recording.name = f"{Path(recording.name).stem}{extension}"

        old_recording = interview.recording
        old_name = old_recording.name if old_recording else ""
        interview.recording = recording
        try:
            interview.save(update_fields=["recording"])
        except Exception:
            new_name = interview.recording.name
            if new_name and new_name != old_name:
                interview.recording.storage.delete(new_name)
            raise
        if old_name and old_name != interview.recording.name:
            old_recording.storage.delete(old_name)
        return Response(InterviewSerializer(interview).data)


class InterviewRecordingDownloadView(APIView):
    permission_classes = [IsCandidate]

    def get(self, request, pk):
        interview = get_object_or_404(
            Interview,
            pk=pk,
            candidate=request.user,
        )
        if not interview.recording:
            raise ValidationError("This interview has no recording.")
        filename = Path(interview.recording.name).name
        extension = Path(filename).suffix.lower()
        try:
            if not interview.recording.storage.exists(
                interview.recording.name
            ):
                raise NotFound("The interview recording file is not available.")
            recording_file = interview.recording.open("rb")
        except NotFound:
            raise
        except (FileNotFoundError, OSError):
            raise NotFound("The interview recording file is not available.")

        content_type = _RECORDING_CONTENT_TYPES.get(
            extension,
            "application/octet-stream",
        )
        try:
            size = recording_file.size
        except AttributeError:
            recording_file.seek(0, 2)
            size = recording_file.tell()
            recording_file.seek(0)

        is_download = request.query_params.get("download") != "0"
        byte_range = request.headers.get("Range")
        if not is_download and byte_range:
            match = re.match(r"bytes=(\d*)-(\d*)", byte_range)
            if match:
                start_text, end_text = match.groups()
                try:
                    start = int(start_text) if start_text else 0
                    end = int(end_text) if end_text else size - 1
                    end = min(end, size - 1)
                    if start > end or start >= size:
                        response = HttpResponse(status=416)
                        response["Content-Range"] = f"bytes */{size}"
                        recording_file.close()
                        return response
                    length = end - start + 1
                    recording_file.seek(start)
                    chunk = recording_file.read(length)
                    recording_file.close()
                    response = HttpResponse(chunk, status=206, content_type=content_type)
                    response["Content-Range"] = (
                        f"bytes {start}-{end}/{size}"
                    )
                    response["Content-Length"] = str(length)
                    response["Accept-Ranges"] = "bytes"
                    response["Cache-Control"] = "private, no-store"
                    return response
                except (TypeError, ValueError, OSError):
                    recording_file.seek(0)

        response = FileResponse(
            recording_file,
            as_attachment=is_download,
            filename=filename,
            content_type=content_type,
        )
        response["Accept-Ranges"] = "bytes"
        response["Cache-Control"] = "private, no-store"
        response["Content-Length"] = str(size)
        return response


class QuestionListCreateView(generics.ListCreateAPIView):
    serializer_class = QuestionSerializer
    permission_classes = [IsCandidate]

    def get_interview(self):
        return generics.get_object_or_404(
            Interview,
            pk=self.kwargs["pk"],
            candidate=self.request.user,
        )

    def get_queryset(self):
        interview = self.get_interview()

        return Question.objects.filter(
            interview=interview
        ).order_by("order")

    def perform_create(self, serializer):
        with transaction.atomic():
            interview = Interview.objects.select_for_update().get(
                pk=self.kwargs["pk"],
                candidate=self.request.user,
            )
            if (
                interview.status != Interview.Status.CREATED
                or interview.generation_source
            ):
                raise ValidationError(
                    "Questions can only be added to an ungenerated interview "
                    "that has not been started."
                )
            serializer.save(interview=interview)


class AnswerCreateView(generics.CreateAPIView):
    serializer_class = AnswerSerializer
    permission_classes = [IsCandidate]

    def get_question(self):
        return generics.get_object_or_404(
            Question,
            pk=self.kwargs["pk"],
            interview__candidate=self.request.user,
        )

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        question = self.get_question()
        interview = question.interview

        if Answer.objects.filter(question=question).exists():
            raise ValidationError(
                "An answer has already been submitted "
                "for this question."
            )
        if interview.status != Interview.Status.IN_PROGRESS:
            raise ValidationError(
                "Answers can only be submitted to an in-progress interview."
            )

        if interview.time_limit_seconds and interview.started_at:
            elapsed = (timezone.now() - interview.started_at).total_seconds()
            if elapsed > (interview.time_limit_seconds + 30):
                interview.status = Interview.Status.COMPLETED
                interview.completed_at = timezone.now()
                interview.save(update_fields=["status", "completed_at"])
                raise ValidationError(
                    "The time limit for this interview session has expired."
                )

        ai_consent = request.data.get("ai_consent") is True
        skills = (
            interview.resume.extracted_skills
            if interview.resume_id
            else []
        )
        candidate = interview.candidate
        try:
            evaluation_result = evaluate_interview_answer(
                question_text=question.question_text,
                answer_text=serializer.validated_data["answer_text"],
                expected_criteria=question.expected_criteria,
                skills=skills,
                candidate_names=[
                    candidate.get_full_name(),
                    candidate.username,
                ],
                local_only=not ai_consent,
            )
        except AIServiceError as exc:
            raise AIServiceUnavailable(str(exc)) from exc
        evaluation = evaluation_result.data
        evaluation_source = evaluation_result.source

        answer = None
        interview_expired = False
        try:
            with transaction.atomic():
                interview = Interview.objects.select_for_update().get(
                    pk=interview.pk,
                    candidate=request.user,
                )
                if interview.status != Interview.Status.IN_PROGRESS:
                    raise ValidationError(
                        "Answers can only be submitted to an "
                        "in-progress interview."
                    )
                if Answer.objects.filter(question=question).exists():
                    raise ValidationError(
                        "An answer has already been submitted "
                        "for this question."
                    )

                if interview.time_limit_seconds and interview.started_at:
                    elapsed = (
                        timezone.now() - interview.started_at
                    ).total_seconds()
                    if elapsed > interview.time_limit_seconds + 30:
                        interview.status = Interview.Status.COMPLETED
                        interview.completed_at = timezone.now()
                        interview.save(
                            update_fields=["status", "completed_at"]
                        )
                        interview_expired = True

                if not interview_expired:
                    answer = serializer.save(
                        question=question,
                        evaluation=evaluation,
                        evaluation_source=evaluation_source,
                    )

                    answered_count = Answer.objects.filter(
                        question__interview=interview
                    ).count()
                    interview.current_question = answered_count
                    total_questions = Question.objects.filter(
                        interview=interview
                    ).count()
                    update_fields = ["current_question"]
                    if interview.started_at is None:
                        interview.started_at = timezone.now()
                        update_fields.append("started_at")
                    if answered_count >= total_questions:
                        interview.status = Interview.Status.COMPLETED
                        interview.completed_at = timezone.now()
                        update_fields.extend(["status", "completed_at"])
                    elapsed_seconds = _elapsed_seconds(
                        request.data.get("elapsed_seconds")
                    )
                    if elapsed_seconds is not None:
                        interview.elapsed_seconds = max(
                            interview.elapsed_seconds,
                            int(elapsed_seconds),
                        )
                        update_fields.append("elapsed_seconds")

                    interview.save(update_fields=update_fields)
        except IntegrityError as exc:
            if Answer.objects.filter(question=question).exists():
                raise ValidationError(
                    "An answer has already been submitted for this question."
                ) from exc
            raise

        if interview_expired:
            raise ValidationError(
                "The time limit for this interview session has expired."
            )

        duration_seconds = _elapsed_seconds(
            request.data.get("response_duration_seconds")
        )
        if answer is not None:
            try:
                if duration_seconds is not None:
                    analyze_communication(
                        answer,
                        duration_seconds=duration_seconds,
                    )
                else:
                    analyze_communication(answer)
                recompute_assessment(
                    interview,
                    ai_consent=ai_consent,
                )
            except Exception as exc:
                logger.exception(
                    "Post-save assessment recomputation failed for "
                    "answer %s in interview %s",
                    answer.pk,
                    interview.pk,
                )

        return Response(AnswerSerializer(answer).data, status=201)


class InterviewTranscriptView(APIView):
    permission_classes = [IsCandidate]

    def post(self, request, pk):
        interview = get_object_or_404(
            Interview,
            pk=pk,
            candidate=request.user,
        )
        answer = None
        answer_id = request.data.get("answer")
        if answer_id is not None:
            answer = get_object_or_404(
                Answer,
                pk=answer_id,
                question__interview=interview,
            )
        else:
            answers = Answer.objects.filter(
                question__interview=interview
            ).order_by("question__order")
            if answers.count() == 1:
                answer = answers.first()

        ai_consent = request.data.get("ai_consent") is True
        from .transcription_service import transcribe_interview_recording

        transcript = transcribe_interview_recording(
            interview=interview,
            answer=answer,
            ai_consent=ai_consent,
        )
        return Response(
            InterviewTranscriptSerializer(transcript).data,
            status=200 if transcript.status == "COMPLETED" else 202,
        )

    def get(self, request, pk):
        interview = get_object_or_404(
            Interview,
            pk=pk,
            candidate=request.user,
        )
        transcript = interview.transcripts.order_by("-updated_at", "-created_at").first()
        if transcript is None:
            return Response(
                {"detail": "No transcription has been requested."},
                status=404,
            )
        return Response(InterviewTranscriptSerializer(transcript).data)


class VideoAnalysisView(APIView):
    permission_classes = [IsCandidate]

    def post(self, request, pk):
        interview = get_object_or_404(
            Interview,
            pk=pk,
            candidate=request.user,
        )
        ai_consent = request.data.get("ai_consent") is True
        from .video_analysis_service import analyze_interview_video

        try:
            metrics = analyze_interview_video(interview, ai_consent=ai_consent)
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=400)
        except RuntimeError as exc:
            return Response({"detail": str(exc)}, status=503)

        return Response(
            {
                "behavioral_metrics": BehavioralMetricsSerializer(metrics).data,
                "assessment": (
                    InterviewAssessmentSerializer(interview.assessment).data
                    if hasattr(interview, "assessment")
                    else None
                ),
            },
            status=200,
        )


class BehavioralMetricsView(APIView):
    permission_classes = [IsCandidate]

    def post(self, request, pk):
        interview = get_object_or_404(
            Interview,
            pk=pk,
            candidate=request.user,
        )
        serializer = BehavioralTelemetrySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        observations = data.get("observations", {})
        observations.setdefault("camera_tracking", True)
        observations.setdefault(
            "emotion_recognition",
            "Not implemented; no emotion or psychological classification is performed.",
        )
        observations.setdefault(
            "disclaimer",
            "Behavioral indicators are limited camera-position signals, not psychological or confidence facts.",
        )
        metrics, _ = BehavioralMetrics.objects.update_or_create(
            interview=interview,
            defaults={
                "face_visible_percentage": data[
                    "face_visible_percentage"
                ],
                "eye_contact_percentage": data["eye_contact_percentage"],
                "facial_engagement_percentage": data[
                    "facial_engagement_percentage"
                ],
                "attention_percentage": data["attention_percentage"],
                "face_detected_samples": data["face_detected_samples"],
                "multiple_face_samples": data["multiple_face_samples"],
                "poor_lighting_samples": data["poor_lighting_samples"],
                "response_hesitation_seconds": data.get(
                    "response_hesitation_seconds"
                ),
                "tracking_status": data["tracking_status"],
                "observations": observations,
            },
        )
        ai_consent = request.data.get("ai_consent") is True
        recompute_assessment(interview, ai_consent=ai_consent)
        return Response(
            {
                "behavioral_metrics": {
                    "face_visible_percentage": metrics.face_visible_percentage,
                    "eye_contact_percentage": metrics.eye_contact_percentage,
                    "facial_engagement_percentage": (
                        metrics.facial_engagement_percentage
                    ),
                    "attention_percentage": metrics.attention_percentage,
                    "face_detected_samples": metrics.face_detected_samples,
                    "multiple_face_samples": metrics.multiple_face_samples,
                    "poor_lighting_samples": metrics.poor_lighting_samples,
                    "response_hesitation_seconds": (
                        metrics.response_hesitation_seconds
                    ),
                    "tracking_status": metrics.tracking_status,
                    "observations": metrics.observations,
                }
            },
            status=200,
        )


class InterviewAssessmentView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        interview = get_object_or_404(Interview, pk=pk)
        if (
            request.user.role not in ("RECRUITER", "ADMIN")
            and interview.candidate != request.user
        ):
            raise PermissionDenied(
                "You do not have permission to view this assessment."
            )
        recompute_assessment(
            interview,
            ai_consent=request.query_params.get("ai_consent") == "true",
        )
        transcript = interview.transcripts.order_by("-updated_at", "-created_at").first()
        communication = [
            {
                "answer_id": metric.answer_id,
                "word_count": metric.word_count,
                "words_per_minute": metric.words_per_minute,
                "filler_word_count": metric.filler_word_count,
                "filler_word_rate": metric.filler_word_rate,
                "grammar_issue_count": metric.grammar_issue_count,
                "response_completeness": metric.response_completeness,
                "speech_clarity": metric.speech_clarity,
                "pronunciation_supported": metric.pronunciation_supported,
                "pronunciation_score": metric.pronunciation_score,
                "response_duration_seconds": metric.response_duration_seconds,
                "metrics": metric.metrics,
            }
            for metric in CommunicationMetrics.objects.filter(
                answer__question__interview=interview
            ).select_related("answer__question").order_by("answer__question__order")
        ]
        if hasattr(interview, "behavioral_metrics"):
            behavioral = interview.behavioral_metrics
            behavioral_data = {
                "face_visible_percentage": behavioral.face_visible_percentage,
                "eye_contact_percentage": behavioral.eye_contact_percentage,
                "facial_engagement_percentage": (
                    behavioral.facial_engagement_percentage
                ),
                "attention_percentage": behavioral.attention_percentage,
                "face_detected_samples": behavioral.face_detected_samples,
                "multiple_face_samples": behavioral.multiple_face_samples,
                "poor_lighting_samples": behavioral.poor_lighting_samples,
                "response_hesitation_seconds": (
                    behavioral.response_hesitation_seconds
                ),
                "tracking_status": behavioral.tracking_status,
                "observations": behavioral.observations,
            }
        else:
            behavioral_data = None
        assessment = getattr(interview, "assessment", None)
        feedback = getattr(interview, "assessment_feedback", None)
        return Response(
            {
                "transcript": (
                    InterviewTranscriptSerializer(transcript).data
                    if transcript
                    else None
                ),
                "communication_metrics": communication,
                "behavioral_metrics": behavioral_data,
                "assessment": (
                    InterviewAssessmentSerializer(assessment).data
                    if assessment
                    else None
                ),
                "feedback": (
                    {
                        "strengths": feedback.strengths,
                        "weaknesses": feedback.weaknesses,
                        "communication_suggestions": (
                            feedback.communication_suggestions
                        ),
                        "technical_suggestions": feedback.technical_suggestions,
                        "confidence_recommendations": (
                            feedback.confidence_recommendations
                        ),
                        "practice_recommendations": (
                            feedback.practice_recommendations
                        ),
                        "learning_resources": feedback.learning_resources,
                        "source": feedback.source,
                        "disclaimer": feedback.disclaimer,
                    }
                    if feedback
                    else None
                ),
            }
        )


class InterviewTemplateListView(APIView):
    """List available interview templates for fast mock session creation."""
    permission_classes = [IsCandidate]

    def get(self, request):
        return Response(INTERVIEW_TEMPLATES)


class DomainListView(APIView):
    """List technical domains and their primary skills and focus areas."""
    permission_classes = [IsCandidate]

    def get(self, request):
        return Response(list(DOMAIN_PROFILES.values()))


class RecruiterCandidateListView(APIView):
    """Recruiters can inspect candidates and their mock interview progress."""
    permission_classes = [IsRecruiterOrAdmin]

    def get(self, request):
        candidates = User.objects.filter(role=User.Role.CANDIDATE).prefetch_related("interviews")
        results = []
        for cand in candidates:
            all_interviews = cand.interviews.all()
            completed = [i for i in all_interviews if i.status == Interview.Status.COMPLETED]
            results.append({
                "id": cand.id,
                "username": cand.username,
                "email": cand.email,
                "first_name": cand.first_name,
                "last_name": cand.last_name,
                "total_interviews": len(all_interviews),
                "completed_interviews": len(completed),
                "latest_interview_id": all_interviews.order_by("-created_at").values_list("id", flat=True).first() if all_interviews else None,
            })
        return Response(results)


class RecruiterInterviewDetailView(APIView):
    """Recruiters can view a candidate interview along with questions and evaluations."""
    permission_classes = [IsRecruiterOrAdmin]

    def get(self, request, pk):
        interview = get_object_or_404(Interview, pk=pk)
        interview_data = InterviewSerializer(interview).data
        questions_data = QuestionSerializer(
            interview.questions.all().order_by("order"),
            many=True,
        ).data
        return Response({
            "interview": interview_data,
            "questions": questions_data,
        })
