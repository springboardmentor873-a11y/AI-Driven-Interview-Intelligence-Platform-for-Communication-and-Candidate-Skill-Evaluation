"""Persistent storage abstraction supporting local disk (dev) and Supabase Storage (cloud)."""

from __future__ import annotations

import asyncio
import logging
import uuid
from pathlib import Path
from typing import Protocol
from urllib.parse import quote

import httpx

from app.core.config import Settings

logger = logging.getLogger(__name__)

_SUPABASE_SCHEME = "supabase://"


class StorageError(RuntimeError):
    """Raised when the configured storage backend fails an I/O operation."""


class ResumeStorageBackend(Protocol):
    async def save_file(
        self,
        *,
        user_id: uuid.UUID,
        resume_id: uuid.UUID,
        ext: str,
        file_bytes: bytes,
        content_type: str,
    ) -> str: ...

    async def download_file(self, storage_path: str) -> bytes: ...

    async def delete_file(self, storage_path: str | None, *, strict: bool = False) -> None: ...


class LocalResumeStorage:
    """Persist resume binaries on isolated local disk (Docker volume / development)."""

    def __init__(self, base_upload_dir: str = "uploads/resumes") -> None:
        self.base_upload_dir = Path(base_upload_dir)

    async def save_file(
        self,
        *,
        user_id: uuid.UUID,
        resume_id: uuid.UUID,
        ext: str,
        file_bytes: bytes,
        content_type: str,
    ) -> str:
        def _write() -> str:
            user_folder = self.base_upload_dir / str(user_id)
            user_folder.mkdir(parents=True, exist_ok=True)
            dest = user_folder / f"{resume_id}{ext}"
            dest.write_bytes(file_bytes)
            return str(dest)

        try:
            return await asyncio.to_thread(_write)
        except OSError as exc:
            logger.error("Local storage write failed: %s", type(exc).__name__)
            raise StorageError("Unable to store uploaded resume document.") from exc

    async def download_file(self, storage_path: str) -> bytes:
        def _read() -> bytes:
            path = Path(storage_path)
            if not path.is_file():
                raise FileNotFoundError("Resume file not found on storage")
            return path.read_bytes()

        return await asyncio.to_thread(_read)

    async def delete_file(self, storage_path: str | None, *, strict: bool = False) -> None:
        if not storage_path or storage_path.startswith(_SUPABASE_SCHEME):
            return

        def _unlink() -> None:
            path = Path(storage_path)
            if path.is_file():
                path.unlink()

        try:
            await asyncio.to_thread(_unlink)
        except OSError as exc:
            logger.warning("Local storage delete failed: %s", type(exc).__name__)
            if strict:
                raise StorageError("Unable to delete stored resume document.") from exc


class SupabaseResumeStorage:
    """Persist private resume binaries in Supabase Storage using backend secret key (`apikey`).

    Compatible with Supabase projects that have the Data API disabled (uses `/storage/v1` only).
    Never exposes secrets or public bucket URLs to clients.
    """

    def __init__(
        self,
        *,
        supabase_url: str,
        secret_key: str,
        bucket: str = "resumes",
        timeout_seconds: int = 30,
    ) -> None:
        self.supabase_url = supabase_url.strip().rstrip("/")
        self._secret_key = secret_key.strip()
        self.bucket = bucket.strip()
        self.timeout_seconds = timeout_seconds

    def _auth_headers(self) -> dict[str, str]:
        headers = {"apikey": self._secret_key}
        # Support legacy JWT service_role keys if explicitly supplied, while keeping modern
        # opaque sb_secret_... keys strictly in the `apikey` header as required by Supabase.
        if self._secret_key.startswith("eyJ") and self._secret_key.count(".") == 2:
            headers["Authorization"] = f"Bearer {self._secret_key}"
        return headers

    @staticmethod
    def _encode_path(path: str) -> str:
        return quote(path.lstrip("/"), safe="/")

    def _build_locator(self, object_key: str) -> str:
        return f"{_SUPABASE_SCHEME}{self.bucket}/{object_key}"

    def _parse_locator(self, storage_path: str) -> tuple[str, str]:
        if storage_path.startswith(_SUPABASE_SCHEME):
            rest = storage_path[len(_SUPABASE_SCHEME) :]
            if "/" not in rest:
                raise FileNotFoundError("Invalid cloud storage locator.")
            bucket, key = rest.split("/", 1)
            return bucket, key
        return self.bucket, storage_path.lstrip("/")

    async def save_file(
        self,
        *,
        user_id: uuid.UUID,
        resume_id: uuid.UUID,
        ext: str,
        file_bytes: bytes,
        content_type: str,
    ) -> str:
        object_key = f"{user_id}/{resume_id}{ext}"
        url = (
            f"{self.supabase_url}/storage/v1/object/"
            f"{quote(self.bucket, safe='')}/{self._encode_path(object_key)}"
        )
        headers = {
            **self._auth_headers(),
            "Content-Type": content_type,
            "x-upsert": "true",
        }
        try:
            async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
                resp = await client.post(url, headers=headers, content=file_bytes)
        except httpx.HTTPError as exc:
            logger.error("Supabase Storage upload request failed: %s", type(exc).__name__)
            raise StorageError("Unable to store uploaded resume document.") from exc

        if resp.status_code >= 400:
            logger.error("Supabase Storage upload returned HTTP %s", resp.status_code)
            raise StorageError("Unable to store uploaded resume document.")

        return self._build_locator(object_key)

    async def download_file(self, storage_path: str) -> bytes:
        if not storage_path:
            raise FileNotFoundError("Resume file not found on storage")
        # Fall back to local disk only if row holds a pre-cloud filesystem path that exists
        if not storage_path.startswith(_SUPABASE_SCHEME):
            def _read_local_fallback() -> bytes | None:
                p = Path(storage_path)
                return p.read_bytes() if p.is_file() else None

            local_bytes = await asyncio.to_thread(_read_local_fallback)
            if local_bytes is not None:
                return local_bytes

        bucket, object_key = self._parse_locator(storage_path)
        url = (
            f"{self.supabase_url}/storage/v1/object/authenticated/"
            f"{quote(bucket, safe='')}/{self._encode_path(object_key)}"
        )
        try:
            async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
                resp = await client.get(url, headers=self._auth_headers())
        except httpx.HTTPError as exc:
            logger.error("Supabase Storage download request failed: %s", type(exc).__name__)
            raise StorageError("Unable to retrieve stored resume document.") from exc

        if resp.status_code in {400, 404}:
            raise FileNotFoundError("Resume file not found on storage")
        if resp.status_code >= 400:
            logger.error("Supabase Storage download returned HTTP %s", resp.status_code)
            raise StorageError("Unable to retrieve stored resume document.")
        return resp.content

    async def delete_file(self, storage_path: str | None, *, strict: bool = False) -> None:
        if not storage_path:
            return
        if not storage_path.startswith(_SUPABASE_SCHEME):
            # Ignore non-cloud paths cleanly during cleanup
            return

        bucket, object_key = self._parse_locator(storage_path)
        url = f"{self.supabase_url}/storage/v1/object/{quote(bucket, safe='')}"
        headers = {**self._auth_headers(), "Content-Type": "application/json"}
        try:
            async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
                resp = await client.request(
                    "DELETE",
                    url,
                    headers=headers,
                    json={"prefixes": [object_key]},
                )
        except httpx.HTTPError as exc:
            logger.warning("Supabase Storage delete request failed: %s", type(exc).__name__)
            if strict:
                raise StorageError("Unable to delete stored resume document.") from exc
            return

        if resp.status_code >= 400 and resp.status_code != 404:
            logger.warning("Supabase Storage delete returned HTTP %s", resp.status_code)
            if strict:
                raise StorageError("Unable to delete stored resume document.")


def get_storage_backend(settings: Settings) -> ResumeStorageBackend:
    """Construct the active resume storage backend from application settings."""
    if settings.storage_backend == "supabase":
        return SupabaseResumeStorage(
            supabase_url=settings.supabase_url,
            secret_key=settings.supabase_secret_key.get_secret_value(),
            bucket=settings.supabase_storage_bucket,
            timeout_seconds=settings.supabase_storage_timeout_seconds,
        )
    return LocalResumeStorage(base_upload_dir=settings.resume_upload_dir)
