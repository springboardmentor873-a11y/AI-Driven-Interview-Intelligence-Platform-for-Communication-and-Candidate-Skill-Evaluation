"""Health checks for load balancers and Docker (Milestone 4, Day 7).

  GET /api/health/        the original answer, kept so nothing that already calls it breaks
  GET /api/health/live/   the process is up and answering. Use it to decide when to restart a container.
  GET /api/health/ready/  it can really do work: the database answers, every migration is applied and the cache works.
                          Use it to decide when to send traffic. 503 while any check fails.

These are answered by `HealthMiddleware` before the rest of the app runs. That way a load balancer calling with the
server's own address (which is not in ALLOWED_HOSTS) and over plain http (no redirect to https) still gets an
answer. The answers never include error text or settings, only "ok" or "failed" per check.
"""
import json
import logging
import os

from django.core.cache import cache
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.http import HttpResponse

logger = logging.getLogger(__name__)

PATHS = {"/api/health/": "basic", "/api/health/live/": "live", "/api/health/live": "live", "/api/health/ready/": "ready", "/api/health/ready": "ready"}


def version():
    return os.getenv("APP_VERSION", "unknown")


def _database():
    with connection.cursor() as cursor:
        cursor.execute("SELECT 1")
        cursor.fetchone()


def _migrations():
    executor = MigrationExecutor(connection)
    if executor.migration_plan(executor.loader.graph.leaf_nodes()):
        raise RuntimeError("migrations are waiting")


def _cache():
    cache.set("health:probe", "ok", timeout=30)
    if cache.get("health:probe") != "ok":
        raise RuntimeError("cache did not answer")


CHECKS = {"database": _database, "migrations": _migrations, "cache": _cache}


def live():
    return 200, {"status": "ok", "check": "live", "version": version()}


def basic():
    return 200, {"status": "ok"}


def ready():
    results = {}
    for name, check in CHECKS.items():
        try:
            check()
            results[name] = "ok"
        except Exception as exc:  # noqa: BLE001 - report failure, never the reason
            logger.warning("Readiness check %s failed: %s", name, exc)
            results[name] = "failed"
            if name == "database":  # the others need the database, so they would only repeat the same failure
                results.update({other: "skipped" for other in CHECKS if other not in results})
                break
    healthy = all(value == "ok" for value in results.values())
    return (200 if healthy else 503), {"status": "ok" if healthy else "unavailable", "check": "ready", "version": version(), "checks": results}


HANDLERS = {"basic": basic, "live": live, "ready": ready}


class HealthMiddleware:
    """Answers the health URLs itself, before host checks, redirects and CORS."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        kind = PATHS.get(request.path_info) if request.method in ("GET", "HEAD") else None
        if kind is None:
            return self.get_response(request)
        status, payload = HANDLERS[kind]()
        response = HttpResponse(b"" if request.method == "HEAD" else json.dumps(payload), status=status, content_type="application/json")
        response["Cache-Control"] = "no-store"
        return response
