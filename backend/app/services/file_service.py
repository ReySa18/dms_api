"""DMS Backend API - File Service (Business Logic)."""

from __future__ import annotations

import os
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional, Tuple

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.core.exceptions import (
    ConflictException,
    FileTooLargeException,
    NotFoundException,
    BadRequestException,
)
from app.models.audit_log import AuditAction
from app.models.file import File
from app.repositories.file_repo import FileRepository
from app.services.audit_service import AuditService
from app.services.notification_service import NotificationService

logger = structlog.get_logger()
settings = get_settings()


class FileService:
    """Business logic for file management."""

    def __init__(self, db: AsyncSession):
        self.db = db
        self.repo = FileRepository(db)
        self.audit_service = AuditService(db)
        self.notification_service = NotificationService(db)

    async def upload_file(
        self,
        file_content: bytes,
        original_filename: str,
        display_name: str,
        folder_id: int,
        division_id: int,
        uploaded_by: int,
        uploader_name: str,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> File:
        """Upload flow per PRD §7.4."""
        from app.utils.validators import validate_file
        from app.utils.checksum import compute_checksum

        # 1. Validate file
        file_type = validate_file(original_filename, file_content, len(file_content))

        # 2. Compute checksum
        checksum = compute_checksum(file_content)

        # 3. Check duplicate
        duplicate = await self.repo.check_duplicate(checksum, folder_id)
        if duplicate:
            raise ConflictException(
                message="A file with identical content already exists in this folder."
            )

        # 4. Save to filesystem
        sanitized = self._sanitize_filename(original_filename)
        relative_path = f"{division_id}/{folder_id}/{uuid.uuid4()}_{sanitized}"
        full_path = Path(settings.UPLOAD_DIR) / relative_path
        full_path.parent.mkdir(parents=True, exist_ok=True)
        full_path.write_bytes(file_content)

        # 5. Create file record
        file_record = File(
            name=display_name or sanitized,
            original_filename=original_filename,
            file_type=file_type.upper(),
            file_path=str(relative_path),
            file_size=len(file_content),
            folder_id=folder_id,
            division_id=division_id,
            uploaded_by=uploaded_by,
            status="pending",
            checksum=checksum,
        )
        file_record = await self.repo.create(file_record)

        # 6. Audit log
        await self.audit_service.log(
            action=AuditAction.UPLOAD_FILE,
            user_id=uploaded_by,
            entity_type="file",
            entity_id=file_record.id,
            details={
                "filename": original_filename,
                "file_type": file_type,
                "file_size": len(file_content),
            },
            ip_address=ip_address,
            user_agent=user_agent,
        )

        # 7. Notify superadmins
        await self.notification_service.notify_superadmins_file_uploaded(
            division_id=division_id,
            file_name=display_name or sanitized,
            file_id=file_record.id,
            uploader_name=uploader_name,
        )

        return file_record

    async def get_file(self, file_id: int, division_id: int) -> File:
        file = await self.repo.get_by_id_in_division(file_id, division_id)
        if not file:
            raise NotFoundException(message=f"File with id {file_id} not found")
        return file

    async def list_files(
        self, division_id: int, **kwargs
    ) -> Tuple[List[File], int]:
        return await self.repo.list_files(division_id=division_id, **kwargs)

    async def update_file(
        self,
        file_id: int,
        division_id: int,
        updated_by: int,
        name: Optional[str] = None,
        folder_id: Optional[int] = None,
        ip_address: Optional[str] = None,
    ) -> File:
        file = await self.get_file(file_id, division_id)
        changes = {}
        if name is not None:
            file.name = name
            changes["name"] = name
        if folder_id is not None:
            file.folder_id = folder_id
            changes["folder_id"] = folder_id
        file = await self.repo.update(file)
        await self.audit_service.log(
            action=AuditAction.UPDATE_FILE,
            user_id=updated_by,
            entity_type="file",
            entity_id=file.id,
            details=changes,
            ip_address=ip_address,
        )
        return file

    async def delete_file(
        self, file_id: int, division_id: int, deleted_by: int,
        ip_address: Optional[str] = None,
    ) -> None:
        file = await self.get_file(file_id, division_id)
        file_path = Path(settings.UPLOAD_DIR) / file.file_path
        await self.audit_service.log(
            action=AuditAction.DELETE_FILE,
            user_id=deleted_by,
            entity_type="file",
            entity_id=file.id,
            details={"name": file.name},
            ip_address=ip_address,
        )
        await self.repo.delete(file)
        if file_path.exists():
            file_path.unlink()

    async def get_file_path(self, file_id: int, division_id: int) -> Path:
        file = await self.get_file(file_id, division_id)
        full_path = Path(settings.UPLOAD_DIR) / file.file_path
        if not full_path.exists():
            raise NotFoundException(message="File not found on disk")
        return full_path

    async def get_recent_files(self, division_id: int) -> List[File]:
        return await self.repo.get_recent_files(division_id)

    async def get_user_files(
        self, user_id: int, page: int = 1, per_page: int = 20
    ) -> Tuple[List[File], int]:
        return await self.repo.get_user_files(user_id, page, per_page)

    async def search_files(
        self, division_id: int, filename: str, page: int = 1, per_page: int = 20
    ) -> Tuple[List[File], int]:
        return await self.repo.search_files(division_id, filename, page, per_page)

    def _sanitize_filename(self, filename: str) -> str:
        name = os.path.basename(filename)
        name = "".join(c for c in name if c.isalnum() or c in ".-_")
        return name or "unnamed"
