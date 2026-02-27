"""DMS Backend API - Notification Service (Business Logic)."""

from __future__ import annotations

from typing import List, Optional, Tuple

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundException
from app.models.notification import Notification, NotificationType
from app.repositories.notification_repo import NotificationRepository
from app.repositories.user_repo import UserRepository


class NotificationService:
    """Business logic for in-app notifications."""

    def __init__(self, db: AsyncSession):
        self.db = db
        self.repo = NotificationRepository(db)
        self.user_repo = UserRepository(db)

    async def create_notification(
        self,
        user_id: int,
        type: str,
        title: str,
        message: str,
        related_entity_type: Optional[str] = None,
        related_entity_id: Optional[int] = None,
    ) -> Notification:
        notification = Notification(
            user_id=user_id,
            type=type,
            title=title,
            message=message,
            related_entity_type=related_entity_type,
            related_entity_id=related_entity_id,
        )
        return await self.repo.create(notification)

    async def notify_superadmins_file_uploaded(
        self,
        division_id: int,
        file_name: str,
        file_id: int,
        uploader_name: str,
    ) -> None:
        """Notify all active superadmins in the same division about a new upload."""
        superadmins = await self.user_repo.get_superadmins_in_division(division_id)
        for admin in superadmins:
            await self.create_notification(
                user_id=admin.id,
                type=NotificationType.FILE_UPLOADED,
                title="New File Pending Approval",
                message=f"'{file_name}' was uploaded by {uploader_name} and requires approval.",
                related_entity_type="file",
                related_entity_id=file_id,
            )

    async def notify_file_approved(
        self,
        user_id: int,
        file_name: str,
        file_id: int,
        approver_name: str,
    ) -> None:
        await self.create_notification(
            user_id=user_id,
            type=NotificationType.FILE_APPROVED,
            title="File Approved",
            message=f"Your file '{file_name}' was approved by {approver_name}.",
            related_entity_type="file",
            related_entity_id=file_id,
        )

    async def notify_file_rejected(
        self,
        user_id: int,
        file_name: str,
        file_id: int,
        approver_name: str,
        reason: str,
    ) -> None:
        await self.create_notification(
            user_id=user_id,
            type=NotificationType.FILE_REJECTED,
            title="File Rejected",
            message=f"Your file '{file_name}' was rejected by {approver_name}. Reason: {reason}",
            related_entity_type="file",
            related_entity_id=file_id,
        )

    async def list_notifications(
        self,
        user_id: int,
        page: int = 1,
        per_page: int = 20,
        is_read: Optional[bool] = None,
    ) -> Tuple[List[Notification], int]:
        return await self.repo.list_notifications(user_id, page, per_page, is_read)

    async def get_unread_count(self, user_id: int) -> int:
        return await self.repo.get_unread_count(user_id)

    async def mark_as_read(self, notification_id: int, user_id: int) -> Notification:
        notification = await self.repo.mark_as_read(notification_id, user_id)
        if not notification:
            raise NotFoundException(message="Notification not found")
        return notification

    async def mark_all_as_read(self, user_id: int) -> int:
        return await self.repo.mark_all_as_read(user_id)

    async def delete_notification(self, notification_id: int, user_id: int) -> None:
        deleted = await self.repo.delete_notification(notification_id, user_id)
        if not deleted:
            raise NotFoundException(message="Notification not found")

    async def clear_all(self, user_id: int) -> int:
        return await self.repo.clear_all(user_id)
