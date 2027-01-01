import logging
import os

from celery import Celery
from celery.schedules import crontab
from celery.signals import task_failure, task_prerun, task_retry, task_success

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

app = Celery("smarthire")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()
app.conf.beat_schedule = {
    "send-upcoming-interview-reminders": {
        "task": "apps.interviews.tasks.send_upcoming_interview_reminders",
        "schedule": crontab(minute="*/15"),
    },
    "send-pending-assessment-reminders": {
        "task": "apps.interviews.tasks.send_pending_assessment_reminders",
        "schedule": crontab(minute="*/30"),
    },
}

logger = logging.getLogger("celery.lifecycle")


@task_prerun.connect
def _log_task_start(task_id=None, task=None, **_kwargs):
    logger.info(
        "Celery task started: task_name=%s task_id=%s status=STARTED",
        getattr(task, "name", "unknown"),
        task_id,
    )


@task_success.connect
def _log_task_success(sender=None, **_kwargs):
    req = getattr(sender, "request", None)
    logger.info(
        "Celery task succeeded: task_name=%s task_id=%s status=SUCCESS",
        getattr(sender, "name", "unknown"),
        getattr(req, "id", None),
    )


@task_retry.connect
def _log_task_retry(sender=None, request=None, reason=None, **_kwargs):
    logger.warning(
        "Celery task retrying: task_name=%s task_id=%s status=RETRY retries=%s reason=%s",
        getattr(sender, "name", "unknown"),
        getattr(request, "id", None),
        getattr(request, "retries", 0),
        str(reason)[:300],
    )


@task_failure.connect
def _log_task_failure(task_id=None, exception=None, sender=None, **_kwargs):
    logger.error(
        "Celery task failed: task_name=%s task_id=%s status=FAILURE error=%s",
        getattr(sender, "name", "unknown"),
        task_id,
        str(exception)[:300],
    )
