import re
import shutil
import tempfile
from pathlib import Path

import logging

from django.conf import settings
from django.core.files import File
from django.db import IntegrityError, transaction
from django.http import FileResponse, HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.html import escape
from fpdf import FPDF
from rest_framework import generics
from rest_framework.permissions import IsAuthenticated
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import Resume, User
from apps.accounts.permissions import IsCandidate, IsPlatformAdmin, IsRecruiterOrAdmin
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
    ActivityLog,
    Answer,
    BehavioralMetrics,
    CommunicationMetrics,
    Interview,
    InterviewAssessment,
    InterviewTemplate,
    InterviewTranscript,
    Notification,
    PlatformSettings,
    Question,
)
from .notification_service import (
    create_notification,
    notify_admin_event,
    notify_interview_cancelled,
    notify_interview_completed,
    notify_interview_rescheduled,
    notify_interview_scheduled,
)
from .serializers import (
    AnswerSerializer,
    BehavioralMetricsSerializer,
    BehavioralTelemetrySerializer,
    InterviewAssessmentSerializer,
    InterviewTranscriptSerializer,
    InterviewGenerationSerializer,
    InterviewRescheduleSerializer,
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
        return (
            Interview.objects.filter(candidate=self.request.user)
            .select_related("assessment")
            .order_by("-created_at")
        )

    def perform_create(self, serializer):
        serializer.save(candidate=self.request.user)


class GenerateInterviewView(APIView):
    permission_classes = [IsCandidate]
    throttle_scope = "sensitive"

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
                scheduled_at=data.get("scheduled_at"),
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
        if interview.scheduled_at is not None:
            try:
                notify_interview_scheduled(interview)
            except Exception:
                logger.exception("Failed to send scheduled notification for interview %s", interview.pk)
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

    def patch(self, request, *args, **kwargs):
        interview = self.get_object()
        if interview.status in (
            Interview.Status.COMPLETED,
            Interview.Status.ABANDONED,
        ):
            raise ValidationError("Completed or cancelled interviews cannot be rescheduled.")
        serializer = InterviewRescheduleSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        new_scheduled_at = serializer.validated_data["scheduled_at"]
        old_scheduled_at = interview.scheduled_at
        interview.scheduled_at = new_scheduled_at
        interview.save(update_fields=["scheduled_at"])
        if new_scheduled_at is not None and new_scheduled_at != old_scheduled_at:
            try:
                notify_interview_rescheduled(interview)
            except Exception:
                logger.exception("Failed to send reschedule notification for interview %s", interview.pk)
        return Response(InterviewSerializer(interview).data)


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
        try:
            notify_interview_cancelled(interview)
        except Exception:
            logger.exception("Failed to send cancellation notification for interview %s", interview.pk)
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
        from .pipeline_service import enqueue_assessment_pipeline

        enqueue_assessment_pipeline(interview)
        return Response(InterviewSerializer(interview).data)


class InterviewRecordingChunkView(APIView):
    """Chunked recording upload supporting reliable uploads up to 250 MB without buffering in RAM."""

    permission_classes = [IsCandidate]
    MAX_CHUNK_BYTES = 10 * 1024 * 1024
    MAX_TOTAL_BYTES = 250 * 1024 * 1024

    def post(self, request, pk):
        interview = get_object_or_404(
            Interview,
            pk=pk,
            candidate=request.user,
        )
        chunk = request.FILES.get("chunk")
        if chunk is None:
            raise ValidationError({"chunk": "Recording chunk is required."})
        if chunk.size == 0:
            raise ValidationError({"chunk": "Recording chunk cannot be empty."})
        if chunk.size > self.MAX_CHUNK_BYTES:
            raise ValidationError({"chunk": "Chunk size exceeds 10 MB limit."})

        upload_id = str(request.data.get("upload_id", "")).strip()
        if not re.match(r"^[a-zA-Z0-9_-]{8,64}$", upload_id):
            raise ValidationError({"upload_id": "Invalid upload identifier."})
        try:
            chunk_index = int(request.data.get("chunk_index"))
            total_chunks = int(request.data.get("total_chunks"))
        except (TypeError, ValueError):
            raise ValidationError({"chunk_index": "Valid integer chunk_index and total_chunks are required."})

        if total_chunks < 1 or total_chunks > 100 or chunk_index < 0 or chunk_index >= total_chunks:
            raise ValidationError({"chunk_index": "Chunk index is out of bounds."})

        content_type = str(request.data.get("content_type", "")).split(";", 1)[0].strip().lower()
        if content_type not in _RECORDING_EXTENSIONS:
            raise ValidationError({"recording": "Unsupported recording media type."})

        extension = _RECORDING_EXTENSIONS[content_type]
        from .storage_service import is_s3_enabled, upload_s3_chunk

        if is_s3_enabled():
            s3_key = f"interviews/interview-{interview.pk}-{upload_id}{extension}"
            chunk_bytes = b"".join(part for part in chunk.chunks())
            try:
                result = upload_s3_chunk(
                    interview_id=interview.pk,
                    upload_id=upload_id,
                    s3_key=s3_key,
                    content_type=content_type,
                    chunk_index=chunk_index,
                    total_chunks=total_chunks,
                    chunk_bytes=chunk_bytes,
                )
            except ValueError as exc:
                raise ValidationError({"chunk": str(exc)}) from exc

            if not result["completed"]:
                return Response(
                    {
                        "status": "chunk_received",
                        "chunk_index": chunk_index,
                        "total_chunks": total_chunks,
                        "storage": "s3",
                    },
                    status=202,
                )

            old_recording = interview.recording
            old_name = old_recording.name if old_recording else ""
            interview.recording.name = result["key"]
            interview.save(update_fields=["recording"])
            if old_name and old_name != interview.recording.name:
                old_recording.storage.delete(old_name)
            from .pipeline_service import enqueue_assessment_pipeline

            enqueue_assessment_pipeline(interview)
            return Response(InterviewSerializer(interview).data)

        chunk_dir = Path(tempfile.gettempdir()) / f"smarthire_chunks_{interview.pk}_{upload_id}"
        chunk_dir.mkdir(parents=True, exist_ok=True)
        chunk_path = chunk_dir / f"chunk_{chunk_index:04d}.part"
        with open(chunk_path, "wb") as handle:
            for part in chunk.chunks():
                handle.write(part)

        if chunk_index < total_chunks - 1:
            return Response(
                {
                    "status": "chunk_received",
                    "chunk_index": chunk_index,
                    "total_chunks": total_chunks,
                },
                status=202,
            )

        missing = [
            idx
            for idx in range(total_chunks)
            if not (chunk_dir / f"chunk_{idx:04d}.part").exists()
        ]
        if missing:
            raise ValidationError({"chunk": f"Missing recording chunks: {missing}"})

        extension = _RECORDING_EXTENSIONS[content_type]
        assembled_path = chunk_dir / f"assembled{extension}"
        total_size = 0
        try:
            with open(assembled_path, "wb") as dest:
                for idx in range(total_chunks):
                    part_path = chunk_dir / f"chunk_{idx:04d}.part"
                    part_size = part_path.stat().st_size
                    total_size += part_size
                    if total_size > self.MAX_TOTAL_BYTES:
                        raise ValidationError(
                            {"recording": "Recording files must be 250 MB or smaller."}
                        )
                    with open(part_path, "rb") as src:
                        shutil.copyfileobj(src, dest)

            with open(assembled_path, "rb") as assembled_file:
                if not _has_supported_recording_signature(assembled_file, content_type):
                    raise ValidationError(
                        {"recording": "The upload must contain a supported audio or video recording."}
                    )
                assembled_file.seek(0)
                old_recording = interview.recording
                old_name = old_recording.name if old_recording else ""
                interview.recording.save(
                    f"interview-{interview.pk}{extension}",
                    File(assembled_file),
                    save=True,
                )
                if old_name and old_name != interview.recording.name:
                    old_recording.storage.delete(old_name)
        finally:
            shutil.rmtree(chunk_dir, ignore_errors=True)

        from .pipeline_service import enqueue_assessment_pipeline

        enqueue_assessment_pipeline(interview)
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

        from django.http import HttpResponseRedirect
        from .storage_service import generate_presigned_recording_url, is_s3_enabled

        is_download = request.query_params.get("download") != "0"
        if is_s3_enabled():
            presigned_url = generate_presigned_recording_url(
                interview.recording.name,
                expires_in=900,
                download=is_download,
            )
            if request.query_params.get("presigned") == "1":
                return Response({"url": presigned_url, "expires_in": 900}, status=200)
            return HttpResponseRedirect(presigned_url)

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
        if interview.status == Interview.Status.COMPLETED:
            if interview.recording:
                from .pipeline_service import enqueue_assessment_pipeline

                enqueue_assessment_pipeline(interview, ai_consent=ai_consent)
            try:
                notify_interview_completed(interview)
            except Exception:
                logger.exception(
                    "Failed to send interview completion notifications for interview %s",
                    interview.pk,
                )

        return Response(AnswerSerializer(answer).data, status=201)


class InterviewTranscriptView(APIView):
    permission_classes = [IsCandidate]
    throttle_scope = "sensitive"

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
        preserve_answer_text = request.data.get("preserve_answer_text") is True
        if not interview.recording:
            from .transcription_service import transcribe_interview_recording

            transcript = transcribe_interview_recording(
                interview=interview,
                answer=answer,
                ai_consent=ai_consent,
                preserve_answer_text=preserve_answer_text,
            )
            return Response(
                InterviewTranscriptSerializer(transcript).data,
                status=200 if transcript.status == "COMPLETED" else 202,
            )

        from django.conf import settings
        from .models import TaskStatus
        from .pipeline_service import enqueue_transcription_task

        task_record, _ = enqueue_transcription_task(
            interview,
            answer=answer,
            ai_consent=ai_consent,
            preserve_answer_text=preserve_answer_text,
            force=request.data.get("force") is True,
        )

        latest_transcript = interview.transcripts.order_by("-updated_at", "-created_at").first()
        payload = {
            "task_id": task_record.task_id,
            "task_type": TaskStatus.TaskType.TRANSCRIPTION,
            "status": (
                latest_transcript.status
                if getattr(settings, "CELERY_TASK_ALWAYS_EAGER", False) and latest_transcript
                else task_record.status
            ),
            "error_message": task_record.error_message,
        }
        if getattr(settings, "CELERY_TASK_ALWAYS_EAGER", False) and latest_transcript:
            payload.update(InterviewTranscriptSerializer(latest_transcript).data)
        return Response(payload, status=202)

    def patch(self, request, pk):
        """Apply an edited transcript to a specific answer while preserving the original Whisper transcript."""
        interview = get_object_or_404(
            Interview,
            pk=pk,
            candidate=request.user,
        )
        answer_id = request.data.get("answer")
        edited_text = str(request.data.get("edited_text") or "").strip()
        if not answer_id or not edited_text:
            raise ValidationError("Both 'answer' and non-empty 'edited_text' are required.")
        answer = get_object_or_404(
            Answer,
            pk=answer_id,
            question__interview=interview,
        )
        answer.answer_text = edited_text
        answer.save(update_fields=["answer_text"])
        return Response({"answer_id": answer.pk, "answer_text": answer.answer_text})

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
    throttle_scope = "sensitive"

    def post(self, request, pk):
        interview = get_object_or_404(
            Interview,
            pk=pk,
            candidate=request.user,
        )
        if not interview.recording:
            return Response({"detail": "No interview recording has been uploaded yet."}, status=400)

        ai_consent = request.data.get("ai_consent") is True
        from django.conf import settings
        from .models import TaskStatus
        from .pipeline_service import enqueue_video_analysis_task

        task_record, _ = enqueue_video_analysis_task(
            interview,
            ai_consent=ai_consent,
            force=request.data.get("force") is True,
        )

        if getattr(settings, "CELERY_TASK_ALWAYS_EAGER", False):
            interview.refresh_from_db()
            metrics = getattr(interview, "behavioral_metrics", None)
            return Response(
                {
                    "task_id": task_record.task_id,
                    "task_type": TaskStatus.TaskType.VIDEO_ANALYSIS,
                    "status": task_record.status,
                    "error_message": task_record.error_message,
                    "behavioral_metrics": (
                        BehavioralMetricsSerializer(metrics).data if metrics else None
                    ),
                    "assessment": (
                        InterviewAssessmentSerializer(interview.assessment).data
                        if hasattr(interview, "assessment")
                        else None
                    ),
                },
                status=202,
            )

        return Response(
            {
                "task_id": task_record.task_id,
                "task_type": TaskStatus.TaskType.VIDEO_ANALYSIS,
                "status": task_record.status,
                "error_message": task_record.error_message,
            },
            status=202,
        )


class InterviewProcessingStatusView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        interview = get_object_or_404(Interview, pk=pk)
        if request.user.role not in ("RECRUITER", "ADMIN") and interview.candidate_id != request.user.pk:
            raise PermissionDenied("You do not have permission to view this interview status.")

        from .models import TaskStatus

        latest_transcription = (
            interview.background_tasks
            .filter(task_type=TaskStatus.TaskType.TRANSCRIPTION)
            .first()
        )
        latest_video = (
            interview.background_tasks
            .filter(task_type=TaskStatus.TaskType.VIDEO_ANALYSIS)
            .first()
        )

        def serialize_task(record):
            if record is None:
                return {"task_id": None, "status": "UNAVAILABLE", "error_message": ""}
            return {
                "task_id": record.task_id,
                "status": record.status,
                "error_message": record.error_message,
                "updated_at": record.updated_at,
            }

        tasks = [t for t in (latest_transcription, latest_video) if t is not None]
        if any(t.status == TaskStatus.State.FAILED for t in tasks):
            overall_status = TaskStatus.State.FAILED
        elif any(t.status == TaskStatus.State.PROCESSING for t in tasks):
            overall_status = TaskStatus.State.PROCESSING
        elif any(t.status == TaskStatus.State.PENDING for t in tasks):
            overall_status = TaskStatus.State.PENDING
        elif tasks and all(t.status == TaskStatus.State.COMPLETED for t in tasks):
            overall_status = TaskStatus.State.COMPLETED
        else:
            overall_status = "IDLE"

        return Response(
            {
                "interview_id": interview.pk,
                "overall_status": overall_status,
                "transcription": serialize_task(latest_transcription),
                "video_analysis": serialize_task(latest_video),
                "assessment_ready": (
                    hasattr(interview, "assessment")
                    and interview.assessment.overall_score is not None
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
        existing = BehavioralMetrics.objects.filter(interview=interview).first()
        existing_obs = (existing.observations or {}) if existing else {}
        if "post_interview" in existing_obs and "post_interview" not in observations:
            observations["post_interview"] = existing_obs["post_interview"]
        if "live_vs_post_comparison" in existing_obs and "live_vs_post_comparison" not in observations:
            observations["live_vs_post_comparison"] = existing_obs["live_vs_post_comparison"]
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
        has_recording = bool(interview.recording)
        from .models import TaskStatus

        latest_tx_task = (
            interview.background_tasks
            .filter(task_type=TaskStatus.TaskType.TRANSCRIPTION)
            .first()
        )
        latest_vid_task = (
            interview.background_tasks
            .filter(task_type=TaskStatus.TaskType.VIDEO_ANALYSIS)
            .first()
        )

        if not has_recording:
            recording_stage = "unavailable"
        else:
            recording_stage = "completed"

        if not has_recording:
            transcript_stage = "unavailable"
        elif transcript and transcript.status == InterviewTranscript.Status.COMPLETED:
            transcript_stage = "completed"
        elif transcript and transcript.status == InterviewTranscript.Status.FAILED:
            transcript_stage = "failed"
        elif transcript and transcript.status == InterviewTranscript.Status.UNAVAILABLE:
            transcript_stage = "unavailable"
        elif latest_tx_task and latest_tx_task.status == TaskStatus.State.FAILED:
            transcript_stage = "failed"
        elif latest_tx_task and latest_tx_task.status == TaskStatus.State.PROCESSING:
            transcript_stage = "processing"
        elif transcript is not None and transcript.status == InterviewTranscript.Status.PENDING:
            transcript_stage = "processing"
        else:
            transcript_stage = "pending"

        if not has_recording:
            video_stage = "unavailable"
        elif behavioral_data and (behavioral_data.get("observations") or {}).get("eye_gaze_supported"):
            video_stage = "completed"
        elif latest_vid_task and latest_vid_task.status == TaskStatus.State.FAILED:
            video_stage = "failed"
        elif latest_vid_task and latest_vid_task.status == TaskStatus.State.PROCESSING:
            video_stage = "processing"
        else:
            video_stage = "pending"

        has_spoken_metrics = any(
            m.get("response_duration_seconds") is not None for m in communication
        )
        if transcript_stage == "completed" or has_spoken_metrics:
            comm_stage = "completed"
        elif transcript_stage in {"processing", "pending", "failed", "unavailable"}:
            comm_stage = transcript_stage
        elif not has_recording:
            comm_stage = "unavailable"
        else:
            comm_stage = "pending"

        behav_obs = (behavioral_data or {}).get("observations") or {}
        if behavioral_data and (
            behav_obs.get("eye_gaze_supported")
            or (behavioral_data.get("tracking_status") == "AVAILABLE" and not behav_obs.get("framing_only"))
        ):
            behav_stage = "completed"
        elif video_stage in {"processing", "failed", "unavailable"}:
            behav_stage = video_stage
        else:
            behav_stage = "pending"

        if not feedback:
            feedback_stage = "pending"
        elif feedback.is_preliminary or transcript_stage in {"pending", "processing"} or video_stage in {"pending", "processing"}:
            feedback_stage = "preliminary"
        else:
            feedback_stage = "completed"

        pipeline_stages = {
            "interview_completion": "completed" if interview.status == Interview.Status.COMPLETED else "pending",
            "recording_upload": recording_stage,
            "whisper_transcription": transcript_stage,
            "video_analysis": video_stage,
            "communication_metrics": comm_stage,
            "behavioral_analysis": behav_stage,
            "assessment_calculation": (
                "completed"
                if assessment and assessment.overall_score is not None
                else (
                    "processing"
                    if transcript_stage in {"pending", "processing"} or video_stage in {"pending", "processing"}
                    else ("unavailable" if assessment else "pending")
                )
            ),
            "feedback_generation": feedback_stage,
        }
        speech_metrics_scope = (
            "recording_aggregate"
            if any(m.get("response_duration_seconds") is not None for m in communication)
            else "text_draft_only"
        )
        return Response(
            {
                "pipeline_stages": pipeline_stages,
                "task_errors": {
                    "transcription": latest_tx_task.error_message if latest_tx_task and latest_tx_task.status == TaskStatus.State.FAILED else (transcript.error_message if transcript and transcript.status == InterviewTranscript.Status.FAILED else ""),
                    "video_analysis": latest_vid_task.error_message if latest_vid_task and latest_vid_task.status == TaskStatus.State.FAILED else "",
                },
                "speech_metrics_scope": speech_metrics_scope,
                "speech_alignment_note": (
                    "Speech metrics (WPM, filler words, clarity, pronunciation) are computed across the full session recording. Per-question audio segmentation is unavailable."
                    if speech_metrics_scope == "recording_aggregate"
                    else "Text-only indicators; per-question audio segmentation is unavailable until Whisper runs on an uploaded recording."
                ),
                "transcript": (
                    InterviewTranscriptSerializer(transcript).data
                    if transcript
                    else None
                ),
                "communication_metrics": communication,
                "behavioral_metrics": behavioral_data,
                "live_behavioral_metrics": behav_obs.get("live_tracking"),
                "post_interview_behavioral_metrics": behav_obs.get("post_interview"),
                "live_vs_post_comparison": behav_obs.get("live_vs_post_comparison"),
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
                        "is_preliminary": feedback.is_preliminary,
                        "disclaimer": feedback.disclaimer,
                    }
                    if feedback
                    else None
                ),
            }
        )


class InterviewTemplateListView(APIView):
    """List interview templates and allow Recruiters/Admins to create custom templates."""

    def get_permissions(self):
        if self.request.method == "POST":
            return [IsRecruiterOrAdmin()]
        return [IsAuthenticated()]

    def get(self, request):
        custom = [
            {
                "id": f"custom_{t.id}",
                "db_id": t.id,
                "name": t.name,
                "description": t.description,
                "interview_type": t.interview_type,
                "difficulty": t.difficulty,
                "total_questions": t.total_questions,
                "time_limit_seconds": t.time_limit_seconds,
                "domain": t.domain,
                "custom": True,
            }
            for t in InterviewTemplate.objects.all()
        ]
        return Response([*INTERVIEW_TEMPLATES, *custom])

    def post(self, request):
        name = str(request.data.get("name") or "").strip()[:120]
        if not name:
            raise ValidationError({"name": "Template name is required."})
        interview_type = str(request.data.get("interview_type") or "TECHNICAL").upper()
        if interview_type not in dict(Interview.InterviewType.choices):
            raise ValidationError({"interview_type": "Invalid interview type."})
        difficulty = str(request.data.get("difficulty") or "MEDIUM").upper()
        if difficulty not in dict(Interview.Difficulty.choices):
            raise ValidationError({"difficulty": "Invalid difficulty."})
        try:
            total_questions = int(request.data.get("total_questions", 5))
            time_limit_seconds = int(request.data.get("time_limit_seconds", 900))
        except (TypeError, ValueError):
            raise ValidationError("total_questions and time_limit_seconds must be integers.")
        tpl = InterviewTemplate.objects.create(
            name=name,
            description=str(request.data.get("description") or "").strip(),
            interview_type=interview_type,
            difficulty=difficulty,
            total_questions=max(1, min(10, total_questions)),
            time_limit_seconds=max(60, min(7200, time_limit_seconds)),
            domain=str(request.data.get("domain") or "").strip()[:60],
            created_by=request.user,
        )
        ActivityLog.objects.create(
            actor=request.user,
            action="template_created",
            target=f"template:{tpl.id}",
            details=tpl.name,
        )
        return Response(
            {
                "id": f"custom_{tpl.id}",
                "db_id": tpl.id,
                "name": tpl.name,
                "description": tpl.description,
                "interview_type": tpl.interview_type,
                "difficulty": tpl.difficulty,
                "total_questions": tpl.total_questions,
                "time_limit_seconds": tpl.time_limit_seconds,
                "domain": tpl.domain,
                "custom": True,
            },
            status=201,
        )


class InterviewTemplateDetailView(APIView):
    """Recruiters and Admins can edit or delete custom database templates."""

    permission_classes = [IsRecruiterOrAdmin]

    def patch(self, request, pk):
        tpl = get_object_or_404(InterviewTemplate, pk=pk)
        if "name" in request.data:
            name = str(request.data["name"] or "").strip()[:120]
            if not name:
                raise ValidationError({"name": "Template name cannot be empty."})
            tpl.name = name
        if "description" in request.data:
            tpl.description = str(request.data["description"] or "").strip()
        if "interview_type" in request.data:
            it = str(request.data["interview_type"]).upper()
            if it not in dict(Interview.InterviewType.choices):
                raise ValidationError({"interview_type": "Invalid interview type."})
            tpl.interview_type = it
        if "difficulty" in request.data:
            diff = str(request.data["difficulty"]).upper()
            if diff not in dict(Interview.Difficulty.choices):
                raise ValidationError({"difficulty": "Invalid difficulty."})
            tpl.difficulty = diff
        if "total_questions" in request.data:
            tpl.total_questions = max(1, min(10, int(request.data["total_questions"])))
        if "time_limit_seconds" in request.data:
            tpl.time_limit_seconds = max(60, min(7200, int(request.data["time_limit_seconds"])))
        if "domain" in request.data:
            tpl.domain = str(request.data["domain"] or "").strip()[:60]
        tpl.save()
        ActivityLog.objects.create(
            actor=request.user,
            action="template_updated",
            target=f"template:{tpl.id}",
            details=tpl.name,
        )
        return Response({
            "id": f"custom_{tpl.id}",
            "db_id": tpl.id,
            "name": tpl.name,
            "description": tpl.description,
            "interview_type": tpl.interview_type,
            "difficulty": tpl.difficulty,
            "total_questions": tpl.total_questions,
            "time_limit_seconds": tpl.time_limit_seconds,
            "domain": tpl.domain,
            "custom": True,
        })

    def delete(self, request, pk):
        tpl = get_object_or_404(InterviewTemplate, pk=pk)
        name = tpl.name
        tpl.delete()
        ActivityLog.objects.create(
            actor=request.user,
            action="template_deleted",
            target=f"template:{pk}",
            details=name,
        )
        return Response(status=204)


class DomainListView(APIView):
    """List technical domains and their primary skills and focus areas."""
    permission_classes = [IsCandidate]

    def get(self, request):
        return Response(list(DOMAIN_PROFILES.values()))


class RecruiterCandidateListView(APIView):
    """Recruiters can inspect candidates, scores, and their mock interview progress."""
    permission_classes = [IsRecruiterOrAdmin]

    def get(self, request):
        candidates = User.objects.filter(role=User.Role.CANDIDATE).prefetch_related(
            "interviews__assessment",
            "resumes",
        )
        results = []
        for cand in candidates:
            all_interviews = list(cand.interviews.all().order_by("-created_at"))
            completed = [i for i in all_interviews if i.status == Interview.Status.COMPLETED]
            scores = [
                i.assessment.overall_score
                for i in completed
                if getattr(i, "assessment", None) and i.assessment.overall_score is not None
            ]
            latest = all_interviews[0] if all_interviews else None
            latest_assessment = getattr(latest, "assessment", None) if latest else None
            latest_resume = cand.resumes.order_by("-uploaded_at").first()
            results.append({
                "id": cand.id,
                "username": cand.username,
                "email": cand.email,
                "first_name": cand.first_name,
                "last_name": cand.last_name,
                "skills": (latest_resume.extracted_skills or [])[:12] if latest_resume else [],
                "total_interviews": len(all_interviews),
                "completed_interviews": len(completed),
                "average_score": round(sum(scores) / len(scores), 2) if scores else None,
                "latest_score": latest_assessment.overall_score if latest_assessment else None,
                "latest_rating": latest_assessment.rating if latest_assessment else "",
                "category_scores": {
                    "communication": latest_assessment.communication_score if latest_assessment else None,
                    "confidence": latest_assessment.confidence_score if latest_assessment else None,
                    "technical": latest_assessment.technical_score if latest_assessment else None,
                    "professionalism": latest_assessment.professionalism_score if latest_assessment else None,
                },
                "latest_interview_id": latest.id if latest else None,
            })
        return Response(results)


class RecruiterSessionListView(APIView):
    """Recruiters can monitor ongoing and completed candidate interview sessions."""

    permission_classes = [IsRecruiterOrAdmin]

    def get(self, request):
        sessions = (
            Interview.objects.select_related("candidate", "assessment")
            .filter(candidate__role=User.Role.CANDIDATE)
            .order_by("-created_at")[:50]
        )
        return Response([
            {
                "id": s.id,
                "candidate_username": s.candidate.username,
                "target_role": s.target_role,
                "interview_type": s.interview_type,
                "difficulty": s.difficulty,
                "status": s.status,
                "current_question": s.current_question,
                "total_questions": s.total_questions,
                "overall_score": s.assessment.overall_score if getattr(s, "assessment", None) else None,
                "scheduled_at": s.scheduled_at,
                "created_at": s.created_at,
            }
            for s in sessions
        ])


class RecruiterInterviewDetailView(APIView):
    """Recruiters can view a candidate interview along with questions, evaluations, and assessment."""
    permission_classes = [IsRecruiterOrAdmin]

    def get(self, request, pk):
        interview = get_object_or_404(Interview, pk=pk)
        interview_data = InterviewSerializer(interview).data
        questions_data = QuestionSerializer(
            interview.questions.all().order_by("order"),
            many=True,
        ).data
        assessment = getattr(interview, "assessment", None)
        feedback = getattr(interview, "assessment_feedback", None)
        return Response({
            "interview": interview_data,
            "questions": questions_data,
            "assessment": {
                "overall_score": assessment.overall_score if assessment else None,
                "rating": assessment.rating if assessment else "",
                "communication_score": assessment.communication_score if assessment else None,
                "confidence_score": assessment.confidence_score if assessment else None,
                "technical_score": assessment.technical_score if assessment else None,
                "professionalism_score": assessment.professionalism_score if assessment else None,
            },
            "feedback": {
                "strengths": feedback.strengths if feedback else [],
                "weaknesses": feedback.weaknesses if feedback else [],
                "practice_recommendations": feedback.practice_recommendations if feedback else [],
            },
        })


class CandidateAnalyticsView(APIView):
    permission_classes = [IsCandidate]

    def get(self, request):
        interviews = (
            Interview.objects.filter(candidate=request.user)
            .select_related("assessment", "assessment_feedback")
            .order_by("-created_at")
        )
        total = interviews.count()
        completed_list = [i for i in interviews if i.status == Interview.Status.COMPLETED]
        in_progress = sum(1 for i in interviews if i.status in {Interview.Status.IN_PROGRESS, Interview.Status.PAUSED})

        scored_assessments = [
            i.assessment
            for i in completed_list
            if getattr(i, "assessment", None) and i.assessment.overall_score is not None
        ]
        overall_scores = [a.overall_score for a in scored_assessments]
        avg_overall = round(sum(overall_scores) / len(overall_scores), 2) if overall_scores else None
        best_overall = round(max(overall_scores), 2) if overall_scores else None

        def avg_cat(attr):
            vals = [
                getattr(i.assessment, attr)
                for i in completed_list
                if getattr(i, "assessment", None) and getattr(i.assessment, attr) is not None
            ]
            return round(sum(vals) / len(vals), 2) if vals else None

        trends = []
        for i in reversed(completed_list[:20]):
            a = getattr(i, "assessment", None)
            trends.append({
                "id": i.id,
                "target_role": i.target_role,
                "interview_type": i.interview_type,
                "difficulty": i.difficulty,
                "completed_at": i.completed_at or i.created_at,
                "overall_score": a.overall_score if a else None,
                "communication_score": a.communication_score if a else None,
                "confidence_score": a.confidence_score if a else None,
                "technical_score": a.technical_score if a else None,
                "professionalism_score": a.professionalism_score if a else None,
                "rating": a.rating if a else "",
            })

        skills_seen = {}
        for resume in Resume.objects.filter(owner=request.user):
            for skill in resume.extracted_skills or []:
                skills_seen[skill] = skills_seen.get(skill, 0) + 1

        weak_areas = []
        recommendations = []
        for i in completed_list[:5]:
            fb = getattr(i, "assessment_feedback", None)
            if fb:
                for w in fb.weaknesses or []:
                    if w not in weak_areas:
                        weak_areas.append(w)
                for r in fb.practice_recommendations or []:
                    if r not in recommendations:
                        recommendations.append(r)

        return Response({
            "total_interviews": total,
            "completed_interviews": len(completed_list),
            "in_progress_interviews": in_progress,
            "average_overall_score": avg_overall,
            "best_overall_score": best_overall,
            "category_averages": {
                "communication": avg_cat("communication_score"),
                "confidence": avg_cat("confidence_score"),
                "technical": avg_cat("technical_score"),
                "professionalism": avg_cat("professionalism_score"),
            },
            "trends": trends,
            "top_skills": [
                {"skill": k, "count": v}
                for k, v in sorted(skills_seen.items(), key=lambda item: -item[1])[:12]
            ],
            "weak_areas": weak_areas[:6],
            "recommendations": recommendations[:6],
        })


class InterviewReportDownloadView(APIView):
    permission_classes = [IsAuthenticated]

    def perform_content_negotiation(self, request, force=False):
        if request.query_params.get("format") == "pdf":
            renderer = self.get_renderers()[0]
            return (renderer, renderer.media_type)
        return super().perform_content_negotiation(request, force=force)

    def get(self, request, pk):
        interview = get_object_or_404(Interview, pk=pk)
        if request.user.role not in ("RECRUITER", "ADMIN") and interview.candidate != request.user:
            raise PermissionDenied("You do not have permission to download this report.")

        questions = interview.questions.select_related("answer").order_by("order")
        assessment = getattr(interview, "assessment", None)
        feedback = getattr(interview, "assessment_feedback", None)
        behavioral = getattr(interview, "behavioral_metrics", None)

        if request.query_params.get("format") == "json":
            return Response({
                "interview": InterviewSerializer(interview).data,
                "candidate": {
                    "username": interview.candidate.username,
                    "email": interview.candidate.email,
                    "name": interview.candidate.get_full_name(),
                },
                "assessment": {
                    "overall_score": assessment.overall_score if assessment else None,
                    "rating": assessment.rating if assessment else "",
                    "communication_score": assessment.communication_score if assessment else None,
                    "confidence_score": assessment.confidence_score if assessment else None,
                    "technical_score": assessment.technical_score if assessment else None,
                    "professionalism_score": assessment.professionalism_score if assessment else None,
                },
                "questions": QuestionSerializer(questions, many=True).data,
                "feedback": {
                    "strengths": feedback.strengths if feedback else [],
                    "weaknesses": feedback.weaknesses if feedback else [],
                    "practice_recommendations": feedback.practice_recommendations if feedback else [],
                },
            })

        if request.query_params.get("format") == "pdf":
            pdf = FPDF()
            pdf.set_auto_page_break(auto=True, margin=15)
            pdf.add_page()

            def pdf_text(value):
                return str(value or "").encode(
                    "latin-1", "replace"
                ).decode("latin-1")

            def pdf_heading(value):
                pdf.ln(4)
                pdf.set_x(pdf.l_margin)
                pdf.set_font("Helvetica", "B", 13)
                pdf.multi_cell(0, 8, pdf_text(value), new_x="LMARGIN", new_y="NEXT")

            def pdf_paragraph(value):
                pdf.set_x(pdf.l_margin)
                pdf.set_font("Helvetica", size=10)
                pdf.multi_cell(0, 6, pdf_text(value), new_x="LMARGIN", new_y="NEXT")

            pdf.set_font("Helvetica", "B", 17)
            pdf.multi_cell(
                0, 10,
                "SmartHire AI - Interview Assessment Report",
                new_x="LMARGIN",
                new_y="NEXT",
            )

            pdf_heading("Candidate Details")
            candidate_name = (
                interview.candidate.get_full_name()
                or interview.candidate.username
            )
            pdf_paragraph(f"Candidate: {candidate_name}")
            pdf_paragraph(
                f"Email: {interview.candidate.email}"
            )
            pdf_paragraph(
                f"Role: {interview.target_role}"
            )
            pdf_paragraph(
                f"Track: {interview.interview_type}"
            )
            pdf_paragraph(
                f"Difficulty: {interview.difficulty}"
            )
            pdf_paragraph(
                f"Status: {interview.status}"
            )

            pdf_heading("Assessment Scores")
            score_fields = [
                ("Overall", "overall_score"),
                ("Communication", "communication_score"),
                ("Confidence", "confidence_score"),
                ("Technical", "technical_score"),
                ("Professionalism", "professionalism_score"),
            ]

            for label, field in score_fields:
                value = (
                    getattr(assessment, field)
                    if assessment else None
                )
                pdf_paragraph(
                    f"{label}: "
                    f"{'Unavailable' if value is None else value}"
                )

            if behavioral:
                pdf_heading("Behavioral Metrics")
                pdf_paragraph(
                    "Eye contact: "
                    f"{behavioral.eye_contact_percentage}%"
                )
                pdf_paragraph(
                    "Face visible: "
                    f"{behavioral.face_visible_percentage}%"
                )

            pdf_heading("Strengths")
            for item in (
                feedback.strengths if feedback else []
            ):
                pdf_paragraph(f"- {item}")

            pdf_heading("Areas to Improve")
            for item in (
                feedback.weaknesses if feedback else []
            ):
                pdf_paragraph(f"- {item}")

            pdf_heading("Practice Recommendations")
            for item in (
                feedback.practice_recommendations
                if feedback else []
            ):
                pdf_paragraph(f"- {item}")

            pdf_heading("Questions and Evaluations")
            for question in questions:
                answer = getattr(question, "answer", None)
                evaluation = (
                    answer.evaluation or {}
                    if answer else {}
                )

                pdf_heading(f"Question {question.order}")
                pdf_paragraph(question.question_text)
                pdf_paragraph(
                    "Answer: "
                    f"{answer.answer_text if answer else 'Not answered'}"
                )
                pdf_paragraph(
                    "Feedback: "
                    f"{evaluation.get('overall_feedback', 'No evaluation recorded')}"
                )

            response = HttpResponse(
                bytes(pdf.output()),
                content_type="application/pdf",
            )
            response["Content-Disposition"] = (
                f'attachment; filename="smarthire-report-{interview.id}.pdf"'
            )
            return response

        def fmt_score(val):
            return "Unavailable" if val is None else str(val)

        q_html = []
        for q in questions:
            ans = getattr(q, "answer", None)
            ev = (ans.evaluation or {}) if ans else {}
            q_html.append(
                f"<div class='card'><h3>Q{q.order}: {escape(q.question_text)}</h3>"
                f"<p><strong>Answer:</strong> {escape(ans.answer_text if ans else 'Not answered')}</p>"
                f"<p><strong>Feedback:</strong> {escape(ev.get('overall_feedback', 'No evaluation recorded'))}</p></div>"
            )

        strengths_li = "".join(f"<li>{escape(s)}</li>" for s in (feedback.strengths if feedback else []))
        weaknesses_li = "".join(f"<li>{escape(w)}</li>" for w in (feedback.weaknesses if feedback else []))
        recs_li = "".join(f"<li>{escape(r)}</li>" for r in (feedback.practice_recommendations if feedback else []))

        html_doc = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>SmartHire AI Report #{interview.id}</title>
<style>body{{font-family:system-ui,sans-serif;max-width:860px;margin:32px auto;color:#0f172a;line-height:1.5}}
.card{{border:1px solid #cbd5e1;border-radius:10px;padding:16px;margin:12px 0;background:#f8fafc}}
h1,h2{{color:#1e293b}} .grid{{display:grid;grid-template-columns:repeat(4,1fr);gap:10px}}</style></head>
<body>
<h1>SmartHire AI — Interview Assessment Report</h1>
<p><strong>Candidate:</strong> {escape(interview.candidate.get_full_name() or interview.candidate.username)} ({escape(interview.candidate.email)})</p>
<p><strong>Role:</strong> {escape(interview.target_role)} | <strong>Track:</strong> {escape(interview.interview_type)} | <strong>Difficulty:</strong> {escape(interview.difficulty)} | <strong>Status:</strong> {escape(interview.status)}</p>
<div class="card"><h2>Overall Score: {fmt_score(assessment.overall_score if assessment else None)} {escape(f'({assessment.rating})' if assessment and assessment.rating else '')}</h2>
<div class="grid">
<div><strong>Communication (30%):</strong> {fmt_score(assessment.communication_score if assessment else None)}</div>
<div><strong>Confidence (25%):</strong> {fmt_score(assessment.confidence_score if assessment else None)}</div>
<div><strong>Technical (30%):</strong> {fmt_score(assessment.technical_score if assessment else None)}</div>
<div><strong>Professionalism (15%):</strong> {fmt_score(assessment.professionalism_score if assessment else None)}</div>
</div>
{f"<p><strong>Eye contact (MediaPipe iris):</strong> {fmt_score(behavioral.eye_contact_percentage)}% | <strong>Face visible:</strong> {fmt_score(behavioral.face_visible_percentage)}%</p>" if behavioral else ""}
</div>
<h2>Strengths &amp; Improvements</h2>
<div class="card"><strong>Strengths:</strong><ul>{strengths_li or '<li>None recorded</li>'}</ul>
<strong>Areas to Improve:</strong><ul>{weaknesses_li or '<li>None recorded</li>'}</ul>
<strong>Practice Recommendations:</strong><ul>{recs_li or '<li>None recorded</li>'}</ul></div>
<h2>Questions &amp; Evaluations</h2>
{''.join(q_html)}
</body></html>"""
        response = HttpResponse(html_doc, content_type="text/html; charset=utf-8")
        response["Content-Disposition"] = f'attachment; filename="smarthire-report-{interview.id}.html"'
        return response


class NotificationListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        notes = Notification.objects.filter(recipient=request.user)[:30]
        return Response([
            {
                "id": n.id,
                "title": n.title,
                "message": n.message,
                "category": n.category,
                "is_read": n.is_read,
                "interview": n.interview_id,
                "created_at": n.created_at,
            }
            for n in notes
        ])


class NotificationReadView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        note_id = request.data.get("notification_id")
        if note_id is not None:
            note = get_object_or_404(Notification, pk=note_id, recipient=request.user)
            updated = 0
            if not note.is_read:
                note.is_read = True
                note.save(update_fields=["is_read"])
                updated = 1
            return Response({"marked_read": updated})
        qs = Notification.objects.filter(recipient=request.user, is_read=False)
        updated = qs.update(is_read=True)
        return Response({"marked_read": updated})


class NotificationUnreadCountView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        unread_count = Notification.objects.filter(
            recipient=request.user,
            is_read=False,
        ).count()
        return Response({"unread_count": unread_count})


class NotificationDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def delete(self, request, pk):
        note = get_object_or_404(Notification, pk=pk, recipient=request.user)
        note.delete()
        return Response({"deleted": True, "id": pk})


class NotificationPreferencesView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(
            {"email_reminders_enabled": bool(request.user.email_reminders_enabled)}
        )

    def patch(self, request):
        if "email_reminders_enabled" not in request.data:
            raise ValidationError(
                {"email_reminders_enabled": "This boolean field is required."}
            )
        request.user.email_reminders_enabled = bool(
            request.data["email_reminders_enabled"]
        )
        request.user.save(update_fields=["email_reminders_enabled"])
        return Response(
            {"email_reminders_enabled": bool(request.user.email_reminders_enabled)}
        )


class AdminPlatformOverviewView(APIView):
    permission_classes = [IsPlatformAdmin]

    def get(self, request):
        scores = list(
            InterviewAssessment.objects.exclude(overall_score__isnull=True).values_list("overall_score", flat=True)
        )
        return Response({
            "users": {
                "total": User.objects.count(),
                "candidates": User.objects.filter(role=User.Role.CANDIDATE).count(),
                "recruiters": User.objects.filter(role=User.Role.RECRUITER).count(),
                "admins": User.objects.filter(role=User.Role.ADMIN).count(),
            },
            "interviews": {
                "total": Interview.objects.count(),
                "completed": Interview.objects.filter(status=Interview.Status.COMPLETED).count(),
                "in_progress": Interview.objects.filter(status=Interview.Status.IN_PROGRESS).count(),
                "average_score": round(sum(scores) / len(scores), 2) if scores else None,
            },
            "configuration": {
                "gemini_configured": bool(getattr(settings, "GEMINI_API_KEY", "")),
                "speech_provider": getattr(settings, "SPEECH_TRANSCRIPTION_PROVIDER", "local"),
                "smtp_configured": bool(getattr(settings, "EMAIL_HOST", "")),
                "google_oauth_configured": bool(getattr(settings, "GOOGLE_OAUTH_CLIENT_ID", "")),
            },
        })


class AdminPlatformSettingsView(APIView):
    """Admin-only view to read and update configurable platform and AI settings."""

    permission_classes = [IsPlatformAdmin]

    def _serialize(self, obj):
        return {
            "ai_provider": obj.ai_provider,
            "gemini_model": obj.gemini_model,
            "allow_ai_fallback": obj.allow_ai_fallback,
            "default_question_count": obj.default_question_count,
            "default_time_limit_seconds": obj.default_time_limit_seconds,
            "max_recording_mb": obj.max_recording_mb,
            "updated_at": obj.updated_at,
        }

    def get(self, request):
        return Response(self._serialize(PlatformSettings.get_solo()))

    def patch(self, request):
        obj = PlatformSettings.get_solo()
        if "ai_provider" in request.data:
            provider = str(request.data["ai_provider"]).strip().lower()
            if provider not in {"gemini", "local"}:
                raise ValidationError({"ai_provider": "Supported providers: gemini, local."})
            obj.ai_provider = provider
        if "gemini_model" in request.data:
            obj.gemini_model = str(request.data["gemini_model"] or "").strip()[:64] or obj.gemini_model
        if "allow_ai_fallback" in request.data:
            obj.allow_ai_fallback = bool(request.data["allow_ai_fallback"])
        if "default_question_count" in request.data:
            obj.default_question_count = max(1, min(10, int(request.data["default_question_count"])))
        if "default_time_limit_seconds" in request.data:
            obj.default_time_limit_seconds = max(60, min(7200, int(request.data["default_time_limit_seconds"])))
        if "max_recording_mb" in request.data:
            obj.max_recording_mb = max(25, min(250, int(request.data["max_recording_mb"])))
        obj.updated_by = request.user
        obj.save()
        ActivityLog.objects.create(
            actor=request.user,
            action="platform_settings_updated",
            target="platform_settings:1",
            details=f"ai_provider={obj.ai_provider}, model={obj.gemini_model}",
        )
        try:
            notify_admin_event(
                title="Platform settings updated",
                message=f"{request.user.username} updated platform settings (ai_provider={obj.ai_provider}, model={obj.gemini_model}).",
            )
        except Exception:
            logger.exception("Failed to send admin settings update notification")
        return Response(self._serialize(obj))


class AdminActivityLogView(APIView):
    """Admin-only system activity audit log."""

    permission_classes = [IsPlatformAdmin]

    def get(self, request):
        logs = ActivityLog.objects.select_related("actor").all()[:50]
        return Response([
            {
                "id": entry.id,
                "actor": entry.actor.username if entry.actor else "system",
                "action": entry.action,
                "target": entry.target,
                "details": entry.details,
                "created_at": entry.created_at,
            }
            for entry in logs
        ])
