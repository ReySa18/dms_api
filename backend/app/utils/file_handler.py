"""DMS Backend API - File Storage Backend."""

from __future__ import annotations

import os
from abc import ABC, abstractmethod
from pathlib import Path
from typing import AsyncGenerator

import aiofiles


class FileStorageBackend(ABC):
    """Abstract base class for file storage backends."""

    @abstractmethod
    async def save(self, content: bytes, path: str) -> str:
        """Save file and return the storage path."""
        ...

    @abstractmethod
    async def delete(self, path: str) -> None:
        """Delete a file."""
        ...

    @abstractmethod
    async def stream(self, path: str) -> AsyncGenerator[bytes, None]:
        """Stream file content in chunks."""
        ...


class LocalFileStorage(FileStorageBackend):
    """Local filesystem storage backend."""

    def __init__(self, base_dir: str):
        self.base_dir = Path(base_dir)
        self.base_dir.mkdir(parents=True, exist_ok=True)

    async def save(self, content: bytes, path: str) -> str:
        full_path = self._resolve_path(path)
        full_path.parent.mkdir(parents=True, exist_ok=True)
        full_path.write_bytes(content)
        return path

    async def delete(self, path: str) -> None:
        full_path = self._resolve_path(path)
        if full_path.exists():
            full_path.unlink()

    async def stream(self, path: str) -> AsyncGenerator[bytes, None]:
        full_path = self._resolve_path(path)
        chunk_size = 8192
        with open(full_path, "rb") as f:
            while True:
                chunk = f.read(chunk_size)
                if not chunk:
                    break
                yield chunk

    def _resolve_path(self, path: str) -> Path:
        """Resolve and validate path to prevent traversal attacks."""
        full_path = (self.base_dir / path).resolve()
        if not str(full_path).startswith(str(self.base_dir.resolve())):
            raise ValueError("Path traversal detected")
        return full_path
