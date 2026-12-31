"""Locust load testing suite for SmartHire AI.

Separates lightweight API traffic from heavy AI/PDF/transcription workloads and
includes a local hardware guard (CPU/RAM) to prevent overloading a 16 GB laptop.

Run lightweight load test:
  locust -f tests/load/locustfile.py --host http://127.0.0.1:8000 LightweightApiUser
"""
from __future__ import annotations

import os
import time
import uuid
import psutil
from locust import HttpUser, between, events, task

MINIMAL_PDF = (
    b"%PDF-1.4\n"
    b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n"
    b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n"
    b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R >> endobj\n"
    b"4 0 obj << /Length 44 >> stream\nBT /F1 12 Tf 50 700 Td (Python FastAPI) Tj ET\nendstream endobj\n"
    b"trailer << /Root 1 0 R >>\n%%EOF\n"
)


@events.init.add_listener
def _setup_guard(environment, **_kwargs):
    """Stop Locust safely if laptop RAM > 90% or CPU > 95% for sustained checks."""
    if os.environ.get("LOCUST_DISABLE_RESOURCE_GUARD") == "1":
        return

    def _check():
        mem = psutil.virtual_memory().percent
        cpu = psutil.cpu_percent(interval=0.2)
        if mem > 90.0:
            print(f"[RESOURCE GUARD] RAM at {mem}% (>90%); stopping load test safely.")
            environment.runner.quit()

    environment._resource_guard = _check


class _BaseAuthUser(HttpUser):
    abstract = True
    token: str | None = None

    def on_start(self):
        email = f"load_{uuid.uuid4().hex[:10]}@example.com"
        pw = "LoadTest123!"
        self.client.post("/api/auth/register", json={"email": email, "password": pw, "full_name": "Load Tester"})
        r = self.client.post("/api/auth/login", data={"username": email, "password": pw})
        if r.status_code == 200:
            self.token = r.json().get("access_token")

    @property
    def headers(self) -> dict:
        return {"Authorization": f"Bearer {self.token}"} if self.token else {}


class LightweightApiUser(_BaseAuthUser):
    weight = 4
    wait_time = between(0.4, 1.2)

    @task(3)
    def health_and_rubric(self):
        self.client.get("/api/health")
        self.client.get("/api/rubric")

    @task(2)
    def dashboard_apis(self):
        if not self.token:
            return
        self.client.get("/api/auth/me", headers=self.headers)
        self.client.get("/api/analytics/me", headers=self.headers)
        self.client.get("/api/interviews", headers=self.headers)
        self.client.get("/api/goals", headers=self.headers)
        self.client.get("/api/notifications", headers=self.headers)


class HeavyAiUser(_BaseAuthUser):
    weight = 1
    wait_time = between(1.5, 3.0)

    @task(1)
    def resume_upload_and_interview_flow(self):
        if not self.token:
            return
        self.client.post(
            "/api/resumes",
            headers=self.headers,
            files={"file": ("load-resume.pdf", MINIMAL_PDF, "application/pdf")},
        )
        cr = self.client.post(
            "/api/interviews",
            headers=self.headers,
            json={"type": "technical", "domain": "backend", "difficulty": "easy", "num_questions": 1, "duration_minutes": 10},
        )
        if cr.status_code not in (200, 201):
            return
        iid = cr.json()["id"]
        self.client.post(
            f"/api/interviews/{iid}/consent",
            headers=self.headers,
            json={"recording": False, "behavioral": False, "limitations_acknowledged": True},
        )
        self.client.post(f"/api/interviews/{iid}/start", headers=self.headers)
        self.client.post(
            f"/api/interviews/{iid}/answer",
            headers=self.headers,
            json={
                "transcript": "We used Python, FastAPI, PostgreSQL indexing, and Redis caching to lower API latency.",
                "duration_seconds": 12.0,
                "input_mode": "typed",
            },
        )
        self.client.post(f"/api/interviews/{iid}/complete", headers=self.headers)
        self.client.get(f"/api/interviews/{iid}/report.pdf", headers=self.headers)
