"""
URL configuration for config project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.1/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.conf import settings
from django.contrib import admin
from django.db import connection
from django.http import JsonResponse
from django.urls import include, path


def health_check(_request):
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
    except Exception:
        return JsonResponse(
            {"status": "unhealthy", "database": "unavailable"},
            status=503,
        )
    return JsonResponse({"status": "ok", "database": "ok"}, status=200)


def readiness_check(_request):
    db_ok = False
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
        db_ok = True
    except Exception:
        db_ok = False

    broker_url = str(getattr(settings, "CELERY_BROKER_URL", "") or "")
    if broker_url.startswith(("redis://", "rediss://")):
        try:
            import redis

            client = redis.Redis.from_url(broker_url, socket_connect_timeout=1, socket_timeout=1)
            redis_ok = bool(client.ping())
        except Exception:
            redis_ok = False
    else:
        redis_ok = True

    overall_ok = db_ok and redis_ok
    return JsonResponse(
        {
            "status": "ok" if overall_ok else "unhealthy",
            "database": "ok" if db_ok else "unavailable",
            "redis": "ok" if redis_ok else "unavailable",
        },
        status=200 if overall_ok else 503,
    )


urlpatterns = [
    path("health/", health_check, name="health-check"),
    path("health/ready/", readiness_check, name="readiness-check"),
    path("admin/", admin.site.urls),
    path("api/auth/", include("apps.accounts.urls")),
    path("api/interviews/", include("apps.interviews.urls")),
]
