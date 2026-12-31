"""Storage abstraction for interview recordings and media retention.

Supports local volume storage by default and is structured for drop-in AWS S3
integration when STORAGE_BACKEND=s3 + boto3 are configured.
"""
from __future__ import annotations

import logging
import os
import shutil
import time
from pathlib import Path
from .config import settings

log = logging.getLogger("smarthire.storage")

ALLOWED_RECORDING_TYPES = {"video/webm", "audio/webm", "audio/ogg", "audio/wav", "video/mp4", "application/octet-stream"}


class LocalMediaStorage:
    def __init__(self, base_dir: str | None = None):
        self.base_dir = Path(base_dir or settings.media_dir).resolve()

    def _safe_interview_dir(self, interview_id: int) -> Path:
        target = (self.base_dir / str(int(interview_id))).resolve()
        if self.base_dir not in target.parents and target != self.base_dir:
            raise ValueError("Invalid media path")
        return target

    def save_recording(self, interview_id: int, kind: str, data: bytes) -> str:
        folder = self._safe_interview_dir(interview_id)
        folder.mkdir(parents=True, exist_ok=True)
        dest = folder / f"{kind}.webm"
        dest.write_bytes(data)
        return str(dest)

    def get_recording_path(self, interview_id: int, kind: str) -> str | None:
        p = self._safe_interview_dir(interview_id) / f"{kind}.webm"
        return str(p) if p.exists() else None

    def get_recording_bytes(self, interview_id: int, kind: str) -> bytes | None:
        p = self._safe_interview_dir(interview_id) / f"{kind}.webm"
        return p.read_bytes() if p.exists() else None

    def save_resume_file(self, resume_id: int, filename: str, data: bytes) -> str | None:
        folder = (self.base_dir / "resumes" / str(int(resume_id))).resolve()
        folder.mkdir(parents=True, exist_ok=True)
        safe_name = os.path.basename(filename) or "resume.pdf"
        dest = folder / safe_name
        dest.write_bytes(data)
        return str(dest)

    def delete_interview_media(self, interview_id: int) -> None:
        shutil.rmtree(self._safe_interview_dir(interview_id), ignore_errors=True)

    def cleanup_expired(self, retention_days: int | None = None) -> int:
        days = retention_days if retention_days is not None else getattr(settings, "media_retention_days", 90)
        if days <= 0 or not self.base_dir.exists():
            return 0
        cutoff = time.time() - (days * 86400)
        removed = 0
        for item in self.base_dir.iterdir():
            if item.is_dir():
                try:
                    if item.stat().st_mtime < cutoff:
                        shutil.rmtree(item, ignore_errors=True)
                        removed += 1
                except OSError as e:
                    log.warning("Failed to clean expired media dir %s: %s", item, e)
        return removed


class SupabaseMediaStorage:
    """Private Supabase Storage bucket adapter using REST API (no heavy SDK required)."""

    def __init__(self, url: str, service_key: str, bucket: str):
        self.url = url.rstrip("/")
        self.key = service_key
        self.bucket = bucket

    def _headers(self, content_type: str | None = None) -> dict[str, str]:
        h = {"Authorization": f"Bearer {self.key}", "apikey": self.key}
        if content_type:
            h["Content-Type"] = content_type
        return h

    def _upload(self, object_path: str, data: bytes, content_type: str) -> str:
        import httpx
        r = httpx.post(
            f"{self.url}/storage/v1/object/{self.bucket}/{object_path}",
            headers={**self._headers(content_type), "x-upsert": "true"},
            content=data,
            timeout=30,
        )
        r.raise_for_status()
        return f"supabase://{self.bucket}/{object_path}"

    def save_recording(self, interview_id: int, kind: str, data: bytes) -> str:
        ctype = "video/webm" if kind == "video" else "audio/webm"
        return self._upload(f"interviews/{int(interview_id)}/{kind}.webm", data, ctype)

    def get_recording_path(self, interview_id: int, kind: str) -> str | None:
        return None

    def get_recording_bytes(self, interview_id: int, kind: str) -> bytes | None:
        import httpx
        r = httpx.get(
            f"{self.url}/storage/v1/object/authenticated/{self.bucket}/interviews/{int(interview_id)}/{kind}.webm",
            headers=self._headers(),
            timeout=30,
        )
        return r.content if r.status_code == 200 else None

    def save_resume_file(self, resume_id: int, filename: str, data: bytes) -> str | None:
        safe_name = os.path.basename(filename) or "resume.pdf"
        return self._upload(f"resumes/{int(resume_id)}/{safe_name}", data, "application/pdf")

    def delete_interview_media(self, interview_id: int) -> None:
        import httpx
        for kind in ("video", "audio"):
            try:
                httpx.delete(
                    f"{self.url}/storage/v1/object/{self.bucket}/interviews/{int(interview_id)}/{kind}.webm",
                    headers=self._headers(),
                    timeout=15,
                )
            except Exception as e:
                log.warning("Failed to delete remote %s media for %s: %s", kind, interview_id, e)

    def cleanup_expired(self, retention_days: int | None = None) -> int:
        return 0


def get_media_storage() -> LocalMediaStorage | SupabaseMediaStorage:
    if settings.storage_backend == "supabase" and settings.supabase_url and settings.supabase_service_key:
        return SupabaseMediaStorage(settings.supabase_url, settings.supabase_service_key, settings.supabase_storage_bucket)
    return LocalMediaStorage()
