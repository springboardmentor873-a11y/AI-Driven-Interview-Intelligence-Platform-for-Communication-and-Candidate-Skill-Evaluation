"""Upload validation by content, not by file name."""
from fastapi import HTTPException, UploadFile

SIGNATURES = {
    ".pdf": [b"%PDF"],
    ".docx": [b"PK\x03\x04"],
}
MEDIA_SIGNATURES = [b"\x1a\x45\xdf\xa3", b"OggS", b"RIFF"]  # WebM/Matroska, Ogg, WAV


async def read_limited(file: UploadFile, max_bytes: int) -> bytes:
    data = await file.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise HTTPException(413, f"File is larger than {max_bytes // (1024 * 1024)} MB")
    if not data:
        raise HTTPException(400, "The file is empty")
    return data


def check_document(data: bytes, suffix: str) -> None:
    if suffix == ".txt":
        try:
            data[:4096].decode("utf-8")
        except UnicodeDecodeError:
            raise HTTPException(400, "TXT resumes must be UTF-8 text") from None
        return
    sigs = SIGNATURES.get(suffix)
    if not sigs or not any(data.startswith(s) for s in sigs):
        raise HTTPException(400, f"This does not look like a valid {suffix.lstrip('.').upper()} file")


def check_media(data: bytes) -> None:
    # MP4/M4A carry 'ftyp' at byte 4
    if not (any(data.startswith(s) for s in MEDIA_SIGNATURES) or data[4:8] == b"ftyp"):
        raise HTTPException(400, "Unsupported audio or video format")
