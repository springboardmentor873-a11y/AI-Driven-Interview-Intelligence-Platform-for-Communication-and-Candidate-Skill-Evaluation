"""Bounded concurrency & graceful overload protection for heavy AI/CPU endpoints."""
from contextlib import contextmanager
import threading
from fastapi import HTTPException
from .config import settings

_AI_SEMAPHORE = threading.BoundedSemaphore(max(1, getattr(settings, "max_ai_concurrency", 2)))


@contextmanager
def ai_slot(timeout_s: float | None = None):
    wait = timeout_s if timeout_s is not None else float(getattr(settings, "ai_queue_timeout_seconds", 8.0))
    acquired = _AI_SEMAPHORE.acquire(timeout=wait)
    if not acquired:
        raise HTTPException(
            status_code=503,
            detail="AI processing queue is busy. Please retry shortly.",
            headers={"Retry-After": "5"},
        )
    try:
        yield
    finally:
        _AI_SEMAPHORE.release()
