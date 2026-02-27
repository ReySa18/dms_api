"""DMS Backend API - File Validation Utilities."""

from __future__ import annotations

import os

from app.config import get_settings
from app.core.exceptions import BadRequestException, FileTooLargeException

settings = get_settings()

# MIME type mapping for allowed file types
ALLOWED_MIME_TYPES = {
    "pdf": ["application/pdf"],
    "docx": [
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ],
    "xlsx": [
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ],
}


def validate_file(filename: str, content: bytes, size: int) -> str:
    """Validate file by extension, MIME type, and size.

    Returns the file type (e.g. 'pdf', 'docx', 'xlsx').
    Raises BadRequestException or FileTooLargeException.
    """
    # 1. Check extension
    ext = _get_extension(filename)
    if ext not in settings.allowed_extensions_list:
        raise BadRequestException(
            message=f"File type '.{ext}' is not allowed. "
            f"Allowed: {', '.join(settings.allowed_extensions_list)}"
        )

    # 2. Check MIME type
    try:
        import magic
        detected_mime = magic.from_buffer(content[:2048], mime=True)
        allowed_mimes = ALLOWED_MIME_TYPES.get(ext, [])
        if detected_mime not in allowed_mimes:
            raise BadRequestException(
                message=f"File content type '{detected_mime}' does not match expected type for .{ext}"
            )
    except ImportError:
        # python-magic not available, skip MIME validation
        pass

    # 3. Check size
    if size > settings.max_upload_size_bytes:
        raise FileTooLargeException(
            message=f"File size {size} bytes exceeds maximum of {settings.MAX_UPLOAD_SIZE_MB}MB"
        )

    return ext


def _get_extension(filename: str) -> str:
    """Extract and normalize file extension."""
    _, ext = os.path.splitext(filename)
    return ext.lstrip(".").lower()
