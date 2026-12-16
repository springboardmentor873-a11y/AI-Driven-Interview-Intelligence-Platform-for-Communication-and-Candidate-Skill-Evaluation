"""File storage: local disk for development, any S3-compatible bucket in production.

Cloudflare R2 (10 GB free, no egress fees), AWS S3 and Backblaze B2 all work through the S3 API.
Keys look like "resumes/12/abc.pdf"; callers never deal with absolute paths.
"""
import logging
import shutil
import tempfile
from contextlib import contextmanager
from pathlib import Path

from ..config import settings

log = logging.getLogger("smarthire.storage")
_s3 = None


def _client():
    global _s3
    if _s3 is None:
        import boto3
        from botocore.config import Config

        _s3 = boto3.client(
            "s3",
            endpoint_url=settings.s3_endpoint_url or None,
            region_name=settings.s3_region,
            aws_access_key_id=settings.s3_access_key_id,
            aws_secret_access_key=settings.s3_secret_access_key,
            config=Config(signature_version="s3v4", retries={"max_attempts": 3}),
        )
    return _s3


def using_s3() -> bool:
    return settings.storage_backend.lower() == "s3"


def _local(key: str) -> Path:
    root = Path(settings.upload_dir).resolve()
    p = (root / key).resolve()
    if root not in p.parents:
        raise ValueError("Invalid storage key")
    return p


def save(key: str, data: bytes, content_type: str = "application/octet-stream") -> str:
    if using_s3():
        extra = {} if settings.s3_endpoint_url else {"ServerSideEncryption": "AES256"}  # R2 encrypts by default
        _client().put_object(Bucket=settings.s3_bucket, Key=key, Body=data, ContentType=content_type, **extra)
    else:
        p = _local(key)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
    return key


def exists(key: str | None) -> bool:
    if not key:
        return False
    if using_s3():
        try:
            _client().head_object(Bucket=settings.s3_bucket, Key=key)
            return True
        except Exception:
            return False
    try:
        return _local(key).exists()
    except ValueError:
        return False


def read(key: str) -> bytes:
    if using_s3():
        return _client().get_object(Bucket=settings.s3_bucket, Key=key)["Body"].read()
    return _local(key).read_bytes()


def delete(key: str | None) -> None:
    if not key:
        return
    try:
        if using_s3():
            _client().delete_object(Bucket=settings.s3_bucket, Key=key)
        else:
            _local(key).unlink(missing_ok=True)
    except Exception as exc:
        log.warning("Could not delete %s: %s", key, exc)


def delete_prefix(prefix: str) -> None:
    """Remove every object under a prefix (used for account deletion)."""
    try:
        if using_s3():
            c = _client()
            token = None
            while True:
                kw = {"Bucket": settings.s3_bucket, "Prefix": prefix}
                if token:
                    kw["ContinuationToken"] = token
                resp = c.list_objects_v2(**kw)
                objs = [{"Key": o["Key"]} for o in resp.get("Contents", [])]
                if objs:
                    c.delete_objects(Bucket=settings.s3_bucket, Delete={"Objects": objs})
                if not resp.get("IsTruncated"):
                    break
                token = resp.get("NextContinuationToken")
        else:
            p = _local(prefix)
            if p.is_dir():
                shutil.rmtree(p, ignore_errors=True)
    except Exception as exc:
        log.warning("Could not delete prefix %s: %s", prefix, exc)


@contextmanager
def as_local_file(key: str, suffix: str = ""):
    """Yields a filesystem path for libraries that need one (pypdf, Whisper upload)."""
    if not using_s3():
        yield str(_local(key))
        return
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
        tmp.write(read(key))
        path = tmp.name
    try:
        yield path
    finally:
        Path(path).unlink(missing_ok=True)


def check() -> str:
    """Readiness probe."""
    if using_s3():
        _client().head_bucket(Bucket=settings.s3_bucket)
        return "s3"
    Path(settings.upload_dir).mkdir(parents=True, exist_ok=True)
    return "local"
