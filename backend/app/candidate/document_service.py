"""Secure document storage and text extraction service for resumes."""

import io
import os
import re
import uuid
import zipfile
from pathlib import Path

from docx import Document
from pypdf import PdfReader

ALLOWED_EXTENSIONS = {".pdf", ".docx"}
ALLOWED_MIME_TYPES = {
    "application/pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "application/msword",
    "application/octet-stream",
}


def sanitize_filename(filename: str) -> str:
    """Strip directories and non-safe characters to prevent path traversal."""
    name = os.path.basename(filename)
    clean = re.sub(r"[^a-zA-Z0-9_.-]", "_", name)
    return clean[:128] or "resume.pdf"


def validate_file_content(file_bytes: bytes, filename: str) -> str:
    """Validate magic bytes and internal structure of uploaded file."""
    if not file_bytes:
        raise ValueError("Uploaded file is empty.")

    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise ValueError(
            f"Unsupported file format '{ext}'. Only PDF and DOCX files are accepted."
        )

    if ext == ".pdf":
        if b"%PDF-" not in file_bytes[:1024]:
            raise ValueError("File content does not match a valid PDF document.")
        try:
            reader = PdfReader(io.BytesIO(file_bytes))
            if len(reader.pages) == 0:
                raise ValueError("PDF document contains no pages.")
        except Exception as exc:
            raise ValueError(f"Corrupted or invalid PDF file: {exc}") from exc
        return "application/pdf"

    elif ext == ".docx":
        if not file_bytes.startswith(b"PK"):
            raise ValueError("File content does not match a valid DOCX document.")
        try:
            with zipfile.ZipFile(io.BytesIO(file_bytes)) as zf:
                if "word/document.xml" not in zf.namelist():
                    raise ValueError("DOCX archive is missing document.xml.")
        except Exception as exc:
            raise ValueError(f"Corrupted or invalid DOCX file: {exc}") from exc
        return "application/vnd.openxmlformats-officedocument.wordprocessingml.document"

    raise ValueError(f"Unsupported file extension '{ext}'.")


def prepare_upload_metadata(
    file_bytes: bytes,
    filename: str,
    max_size_mb: int = 10,
) -> tuple[str, int, str, str]:
    """Validate size, sanitize filename, inspect magic bytes, and return metadata."""
    max_bytes = max_size_mb * 1024 * 1024
    file_size = len(file_bytes)
    if file_size > max_bytes:
        raise ValueError(
            f"File size ({file_size / (1024 * 1024):.1f} MB) exceeds maximum allowed "
            f"limit of {max_size_mb} MB."
        )

    clean_filename = sanitize_filename(filename)
    detected_mime = validate_file_content(file_bytes, clean_filename)
    ext = Path(clean_filename).suffix.lower()
    return clean_filename, file_size, detected_mime, ext


def save_uploaded_document(
    file_bytes: bytes,
    filename: str,
    user_id: uuid.UUID,
    resume_id: uuid.UUID,
    base_upload_dir: str = "uploads/resumes",
    max_size_mb: int = 10,
) -> tuple[str, str, int, str]:
    """Validate, sanitize, and save resume file into persistent local storage."""
    clean_filename, file_size, detected_mime, ext = prepare_upload_metadata(
        file_bytes, filename, max_size_mb=max_size_mb
    )
    user_folder = Path(base_upload_dir) / str(user_id)
    user_folder.mkdir(parents=True, exist_ok=True)

    dest_path = user_folder / f"{resume_id}{ext}"
    dest_path.write_bytes(file_bytes)

    return str(dest_path), clean_filename, file_size, detected_mime


def extract_text_from_bytes(file_bytes: bytes, filename: str) -> tuple[str | None, str, str | None]:
    """Extract raw text directly from in-memory PDF or DOCX bytes.

    Avoids requiring local filesystem persistence in cloud deployments.
    """
    ext = Path(filename).suffix.lower()

    try:
        if ext == ".pdf":
            reader = PdfReader(io.BytesIO(file_bytes))
            pages_text = [page.extract_text() or "" for page in reader.pages]

            full_text = "\n\n".join(pages_text).strip()
            full_text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", full_text)

            if len(full_text.strip()) < 50:
                return (
                    full_text,
                    "failed_ocr_required",
                    (
                        "This document appears to be a scanned image or contains no selectable "
                        "text. OCR processing is required."
                    ),
                )

            return full_text, "parsed", None

        if ext == ".docx":
            doc = Document(io.BytesIO(file_bytes))
            parts = []
            for p in doc.paragraphs:
                if p.text.strip():
                    parts.append(p.text.strip())

            for table in doc.tables:
                for row in table.rows:
                    row_text = " | ".join(
                        cell.text.strip() for cell in row.cells if cell.text.strip()
                    )
                    if row_text:
                        parts.append(row_text)

            full_text = "\n".join(parts).strip()
            if len(full_text.strip()) < 30:
                return (
                    full_text,
                    "failed_empty",
                    "The uploaded DOCX document contains no readable text content.",
                )

            return full_text, "parsed", None

        return None, "failed", f"Unsupported document format: {ext}"

    except Exception as exc:
        return None, "failed_corrupted", f"Failed to extract text from document: {exc}"


def extract_text_from_file(file_path: str, filename: str) -> tuple[str | None, str, str | None]:
    """Extract raw text from PDF or DOCX file on local disk."""
    path = Path(file_path)
    if not path.is_file():
        return None, "failed", f"File not found on storage: {file_path}"

    return extract_text_from_bytes(path.read_bytes(), filename or path.name)


def delete_stored_document(storage_path: str | None) -> None:
    """Remove file from storage safely."""
    if not storage_path:
        return
    try:
        p = Path(storage_path)
        if p.is_file():
            p.unlink()
    except OSError:
        return
