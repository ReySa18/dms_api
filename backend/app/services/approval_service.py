"""DMS Backend API - Approval Service (Business Logic)."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import List, Optional, Tuple

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictException, NotFoundException
from app.models.audit_log import AuditAction
from app.models.file import File
from app.repositories.file_repo import FileRepository
from app.services.audit_service import AuditService
from app.services.notification_service import NotificationService


class ApprovalService:
    """Business logic for file approval workflow."""

    def __init__(self, db: AsyncSession):
        self.db = db
        self.file_repo = FileRepository(db)
        self.audit_service = AuditService(db)
        self.notification_service = NotificationService(db)

    async def get_pending(
        self, division_id: int, page: int = 1, per_page: int = 20
    ) -> Tuple[List[File], int]:
        return await self.file_repo.get_pending_files(division_id, page, per_page)

    async def approve(
        self,
        file_id: int,
        approver_id: int,
        approver_name: str,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> File:
        file = await self.file_repo.get_by_id(file_id)
        if not file:
            raise NotFoundException(message=f"File with id {file_id} not found")
        if file.status != "pending":
            raise ConflictException(
                message=f"File is already '{file.status}' — only pending files can be approved"
            )

        file.status = "approved"
        file.approved_by = approver_id
        file.approved_at = datetime.now(timezone.utc)
        file = await self.file_repo.update(file)

        await self.audit_service.log(
            action=AuditAction.APPROVE_FILE,
            user_id=approver_id,
            entity_type="file",
            entity_id=file.id,
            details={"name": file.name},
            ip_address=ip_address,
            user_agent=user_agent,
        )

        await self.notification_service.notify_file_approved(
            user_id=file.uploaded_by,
            file_name=file.name,
            file_id=file.id,
            approver_name=approver_name,
        )

        return file

    async def reject(
        self,
        file_id: int,
        reason: str,
        approver_id: int,
        approver_name: str,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> File:
        file = await self.file_repo.get_by_id(file_id)
        if not file:
            raise NotFoundException(message=f"File with id {file_id} not found")
        if file.status != "pending":
            raise ConflictException(
                message=f"File is already '{file.status}' — only pending files can be rejected"
            )

        file.status = "rejected"
        file.approved_by = approver_id
        file.approved_at = datetime.now(timezone.utc)
        file.rejection_reason = reason
        file = await self.file_repo.update(file)

        await self.audit_service.log(
            action=AuditAction.REJECT_FILE,
            user_id=approver_id,
            entity_type="file",
            entity_id=file.id,
            details={"name": file.name, "reason": reason},
            ip_address=ip_address,
            user_agent=user_agent,
        )

        await self.notification_service.notify_file_rejected(
            user_id=file.uploaded_by,
            file_name=file.name,
            file_id=file.id,
            approver_name=approver_name,
            reason=reason,
        )

        return file

    async def get_history(
        self,
        division_id: Optional[int] = None,
        page: int = 1,
        per_page: int = 20,
        status: Optional[str] = None,
    ) -> Tuple[List[File], int]:
        return await self.file_repo.get_approval_history(
            division_id=division_id, page=page, per_page=per_page, status=status
        )
