from contextvars import ContextVar
import json
import logging
import os
import re
import uuid


_request_id_ctx: ContextVar[str] = ContextVar("request_id", default="-")
_SAFE_REQ_ID_RE = re.compile(r"^[A-Za-z0-9_.-]{1,64}$")


def get_current_request_id() -> str:
    return _request_id_ctx.get()


class RequestCorrelationMiddleware:
    """Attach a sanitized X-Request-ID correlation header and logging context per request."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        incoming = str(request.META.get("HTTP_X_REQUEST_ID") or "").strip()
        req_id = incoming if _SAFE_REQ_ID_RE.match(incoming) else uuid.uuid4().hex[:16]
        token = _request_id_ctx.set(req_id)
        try:
            response = self.get_response(request)
            response["X-Request-ID"] = req_id
            return response
        finally:
            _request_id_ctx.reset(token)


class CorrelationLogFilter(logging.Filter):
    """Inject request_id and environment into every log record."""

    def __init__(self, environment: str = "development"):
        super().__init__()
        self.environment = environment

    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = get_current_request_id()
        record.environment = os.getenv("SENTRY_ENVIRONMENT", self.environment)
        return True


class StructuredJsonFormatter(logging.Formatter):
    """Emit structured single-line JSON logs to stdout/stderr for container log aggregation."""

    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "timestamp": self.formatTime(record, datefmt="%Y-%m-%dT%H:%M:%S%z"),
            "level": record.levelname,
            "logger": record.name,
            "environment": getattr(record, "environment", "development"),
            "request_id": getattr(record, "request_id", "-"),
            "message": record.getMessage(),
        }
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False)
