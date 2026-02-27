"""DMS Backend API - SHA-256 Checksum Utility."""

from __future__ import annotations

import hashlib


def compute_checksum(data: bytes) -> str:
    """Compute SHA-256 checksum of file content."""
    return hashlib.sha256(data).hexdigest()
