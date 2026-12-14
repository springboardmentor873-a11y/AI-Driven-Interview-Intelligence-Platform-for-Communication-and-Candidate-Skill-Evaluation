from pathlib import Path

import boto3
from django.conf import settings
from django.core.cache import cache

_MULTIPART_CACHE_TTL_SECONDS = 3600


def is_s3_enabled() -> bool:
    return bool(
        getattr(settings, "USE_S3_STORAGE", False)
        and getattr(settings, "AWS_STORAGE_BUCKET_NAME", "")
    )


def get_s3_client():
    return boto3.client(
        "s3",
        region_name=getattr(settings, "AWS_S3_REGION_NAME", "us-east-1"),
        aws_access_key_id=getattr(settings, "AWS_ACCESS_KEY_ID", None) or None,
        aws_secret_access_key=getattr(settings, "AWS_SECRET_ACCESS_KEY", None) or None,
    )


def _multipart_cache_key(interview_id: int, upload_id: str) -> str:
    return f"s3_multipart:{interview_id}:{upload_id}"


def upload_s3_chunk(
    *,
    interview_id: int,
    upload_id: str,
    s3_key: str,
    content_type: str,
    chunk_index: int,
    total_chunks: int,
    chunk_bytes: bytes,
) -> dict:
    """
    Stream a single MediaRecorder chunk to AWS S3 Multipart Upload.
    Returns {"completed": False, ...} on intermediate chunks, or
    {"completed": True, "key": s3_key} after complete_multipart_upload.
    """
    bucket = settings.AWS_STORAGE_BUCKET_NAME
    client = get_s3_client()
    cache_key = _multipart_cache_key(interview_id, upload_id)
    state = cache.get(cache_key)

    if chunk_index == 0 and state is None:
        created = client.create_multipart_upload(
            Bucket=bucket,
            Key=s3_key,
            ContentType=content_type,
        )
        state = {
            "s3_upload_id": created["UploadId"],
            "key": s3_key,
            "parts": {},
            "total_bytes": 0,
        }
    elif state is None:
        raise ValueError("Multipart upload session not found or expired. Restart upload from chunk 0.")

    try:
        part_number = chunk_index + 1
        resp = client.upload_part(
            Bucket=bucket,
            Key=state["key"],
            UploadId=state["s3_upload_id"],
            PartNumber=part_number,
            Body=chunk_bytes,
        )
        state["parts"][str(part_number)] = resp["ETag"]
        state["total_bytes"] = int(state.get("total_bytes", 0)) + len(chunk_bytes)
        cache.set(cache_key, state, timeout=_MULTIPART_CACHE_TTL_SECONDS)

        if chunk_index < total_chunks - 1:
            return {
                "completed": False,
                "chunk_index": chunk_index,
                "total_chunks": total_chunks,
                "key": state["key"],
            }

        ordered_parts = [
            {"PartNumber": idx + 1, "ETag": state["parts"][str(idx + 1)]}
            for idx in range(total_chunks)
        ]
        client.complete_multipart_upload(
            Bucket=bucket,
            Key=state["key"],
            UploadId=state["s3_upload_id"],
            MultipartUpload={"Parts": ordered_parts},
        )
        cache.delete(cache_key)
        return {
            "completed": True,
            "key": state["key"],
            "total_bytes": state["total_bytes"],
        }
    except Exception:
        try:
            client.abort_multipart_upload(
                Bucket=bucket,
                Key=state["key"],
                UploadId=state["s3_upload_id"],
            )
        except Exception:
            pass
        cache.delete(cache_key)
        raise


def generate_presigned_recording_url(
    key: str,
    *,
    expires_in: int = 900,
    download: bool = False,
) -> str:
    """Generate a temporary AWS S3 presigned URL for secure private playback or download."""
    client = get_s3_client()
    filename = Path(key).name
    disposition = f'attachment; filename="{filename}"' if download else f'inline; filename="{filename}"'
    return client.generate_presigned_url(
        "get_object",
        Params={
            "Bucket": settings.AWS_STORAGE_BUCKET_NAME,
            "Key": key,
            "ResponseContentDisposition": disposition,
        },
        ExpiresIn=expires_in,
    )
