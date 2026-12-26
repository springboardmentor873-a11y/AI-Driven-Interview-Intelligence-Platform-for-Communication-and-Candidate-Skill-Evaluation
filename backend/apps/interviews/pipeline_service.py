from datetime import timedelta
import logging
import uuid

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from .models import Interview, TaskStatus


logger = logging.getLogger(__name__)
_ACTIVE_STATES = (TaskStatus.State.PENDING, TaskStatus.State.PROCESSING)
_STALE_PENDING_AGE = timedelta(seconds=120)
_STALE_PROCESSING_AGE = timedelta(seconds=600)


def _get_active_or_expire_stale(interview, task_type, force=False):
    """
    Return an active TaskStatus only if it is recent; otherwise mark stale/orphaned
    or forced-retry tasks FAILED so a fresh job can be enqueued to Celery.
    """
    active_qs = interview.background_tasks.filter(
        task_type=task_type,
        status__in=_ACTIVE_STATES,
    )
    if force:
        active_qs.update(
            status=TaskStatus.State.FAILED,
            error_message="Superseded by manual retry request.",
        )
        return None

    existing = active_qs.first()
    if existing is None:
        return None

    now = timezone.now()
    age = now - existing.updated_at
    is_stale = (
        (existing.status == TaskStatus.State.PENDING and age > _STALE_PENDING_AGE)
        or (existing.status == TaskStatus.State.PROCESSING and age > _STALE_PROCESSING_AGE)
    )
    if is_stale:
        logger.warning(
            "Expiring stale %s task %s for interview %s (status=%s, age=%s)",
            task_type,
            existing.task_id,
            interview.pk,
            existing.status,
            age,
        )
        TaskStatus.objects.filter(pk=existing.pk).update(
            status=TaskStatus.State.FAILED,
            error_message="Superseded stale/orphaned background task.",
        )
        return None
    return existing


def _dispatch_task(task_record, celery_task, args):
    """Dispatch a Celery task safely, marking TaskStatus FAILED if broker dispatch fails."""
    def _send():
        try:
            celery_task.apply_async(args=args, task_id=task_record.task_id)
        except Exception as exc:
            logger.exception(
                "Failed to dispatch %s task %s for interview %s",
                task_record.task_type,
                task_record.task_id,
                task_record.interview_id,
            )
            TaskStatus.objects.filter(pk=task_record.pk).update(
                status=TaskStatus.State.FAILED,
                error_message=(
                    f"Background worker queue is unavailable ({exc}). "
                    "Ensure Redis and Celery worker are running and retry."
                )[:1000],
            )

    if getattr(settings, "CELERY_TASK_ALWAYS_EAGER", False):
        _send()
    else:
        transaction.on_commit(_send)


def enqueue_transcription_task(
    interview,
    *,
    answer=None,
    ai_consent=False,
    preserve_answer_text=False,
    force=False,
):
    """Enqueue Whisper transcription for an interview, deduplicating active jobs."""
    from .transcription_service import run_transcription_task

    existing = _get_active_or_expire_stale(
        interview,
        TaskStatus.TaskType.TRANSCRIPTION,
        force=force,
    )
    if existing is not None:
        return existing, False

    task_id = str(uuid.uuid4())
    task_record = TaskStatus.objects.create(
        interview=interview,
        task_id=task_id,
        task_type=TaskStatus.TaskType.TRANSCRIPTION,
        status=TaskStatus.State.PENDING,
    )
    _dispatch_task(
        task_record,
        run_transcription_task,
        [
            interview.pk,
            answer.pk if answer else None,
            ai_consent,
            preserve_answer_text,
        ],
    )
    task_record.refresh_from_db()
    return task_record, True


def enqueue_video_analysis_task(
    interview,
    *,
    ai_consent=False,
    max_samples=20,
    force=False,
):
    """Enqueue MediaPipe video analysis for an interview, deduplicating active jobs."""
    from .video_analysis_service import run_video_analysis_task

    existing = _get_active_or_expire_stale(
        interview,
        TaskStatus.TaskType.VIDEO_ANALYSIS,
        force=force,
    )
    if existing is not None:
        return existing, False

    task_id = str(uuid.uuid4())
    task_record = TaskStatus.objects.create(
        interview=interview,
        task_id=task_id,
        task_type=TaskStatus.TaskType.VIDEO_ANALYSIS,
        status=TaskStatus.State.PENDING,
    )
    _dispatch_task(
        task_record,
        run_video_analysis_task,
        [interview.pk, ai_consent, max_samples],
    )
    task_record.refresh_from_db()
    return task_record, True


def enqueue_assessment_pipeline(
    interview,
    *,
    ai_consent=False,
    preserve_answer_text=True,
):
    """
    Automatically enqueue independent Whisper transcription and MediaPipe video
    analysis tasks once an interview is completed and a recording is attached.
    """
    if interview.status != Interview.Status.COMPLETED or not interview.recording:
        return None

    transcription_task, _ = enqueue_transcription_task(
        interview,
        answer=None,
        ai_consent=ai_consent,
        preserve_answer_text=preserve_answer_text,
        force=False,
    )
    video_task, _ = enqueue_video_analysis_task(
        interview,
        ai_consent=ai_consent,
        force=False,
    )
    return {
        "transcription_task_id": transcription_task.task_id,
        "transcription_status": transcription_task.status,
        "video_analysis_task_id": video_task.task_id,
        "video_analysis_status": video_task.status,
    }
