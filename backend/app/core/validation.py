"""Upload validation. Never trust the client-supplied content type."""

import io
import zipfile

from app.core.config import settings
from app.core.errors import ValidationError

MAGIC_SIGNATURES: tuple[tuple[bytes, str], ...] = (
    (b"%PDF", "application/pdf"),
    (b"\x89PNG\r\n\x1a\n", "image/png"),
    (b"\xff\xd8\xff", "image/jpeg"),
)

DOCX_TYPE = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"

EXTENSIONS = {
    "application/pdf": ".pdf",
    "image/png": ".png",
    "image/jpeg": ".jpg",
    DOCX_TYPE: ".docx",
}


def _is_docx(data: bytes) -> bool:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            return "word/document.xml" in archive.namelist()
    except zipfile.BadZipFile:
        return False


def sniff_content_type(data: bytes) -> str | None:
    for signature, content_type in MAGIC_SIGNATURES:
        if data.startswith(signature):
            return content_type
    if data.startswith(b"PK\x03\x04") and _is_docx(data):
        return DOCX_TYPE
    return None


def validate_upload(data: bytes, *, allowed: set[str] | None = None) -> str:
    """Return the sniffed content type or raise ValidationError."""
    if not data:
        raise ValidationError("Uploaded file is empty")

    if len(data) > settings.max_upload_bytes:
        raise ValidationError(
            f"File exceeds the {settings.max_upload_mb} MB upload limit"
        )

    content_type = sniff_content_type(data)
    if content_type is None:
        raise ValidationError("Unsupported file format. Allowed: PDF, PNG, JPEG")

    allowed = allowed or settings.allowed_artwork_type_set
    if content_type not in allowed:
        raise ValidationError(f"Content type {content_type} is not allowed")

    return content_type
