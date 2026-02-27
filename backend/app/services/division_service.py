"""DMS Backend API - Division Service (Business Logic)."""

from __future__ import annotations

from typing import List, Optional, Tuple

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cache import (
    get_cached_division_stats,
    invalidate_division_stats,
    set_cached_division_stats,
)
from app.core.exceptions import BadRequestException, ConflictException, NotFoundException
from app.models.audit_log import AuditAction
from app.models.division import Division
from app.models.file import File
from app.models.folder import Folder
from app.models.user import User
from app.services.audit_service import AuditService


class DivisionService:
    """Business logic for division management."""

    def __init__(self, db: AsyncSession):
        self.db = db
        self.audit_service = AuditService(db)

    async def _fetch_stats(self, division_id: int) -> dict:
        """Fetch folder/file/user counts for a division, using cache when available."""
        cached = await get_cached_division_stats(division_id)
        if cached is not None:
            return cached

        folder_count = (await self.db.execute(
            select(func.count(Folder.id)).where(Folder.division_id == division_id)
        )).scalar() or 0

        file_count = (await self.db.execute(
            select(func.count(File.id)).where(File.division_id == division_id)
        )).scalar() or 0

        user_count = (await self.db.execute(
            select(func.count(User.id)).where(User.division_id == division_id)
        )).scalar() or 0

        stats = {"folder_count": folder_count, "file_count": file_count, "user_count": user_count}
        await set_cached_division_stats(division_id, stats)
        return stats

    async def list_divisions(
        self, user_division_id: Optional[int] = None, is_superadmin: bool = False
    ) -> List[dict]:
        """List divisions. Non-superadmins see only their own division."""
        query = select(Division).order_by(Division.name.asc())

        if not is_superadmin and user_division_id:
            query = query.where(Division.id == user_division_id)

        result = await self.db.execute(query)
        divisions = result.scalars().all()

        division_list = []
        for div in divisions:
            stats = await self._fetch_stats(div.id)
            division_list.append({
                "id": div.id,
                "name": div.name,
                "description": div.description,
                "created_by": div.created_by,
                "folder_count": stats["folder_count"],
                "file_count": stats["file_count"],
                "user_count": stats["user_count"],
                "created_at": div.created_at,
                "updated_at": div.updated_at,
            })

        return division_list

    async def get_division(self, division_id: int) -> dict:
        result = await self.db.execute(
            select(Division).where(Division.id == division_id)
        )
        div = result.scalar_one_or_none()
        if not div:
            raise NotFoundException(message=f"Division with id {division_id} not found")

        stats = await self._fetch_stats(div.id)

        return {
            "id": div.id,
            "name": div.name,
            "description": div.description,
            "created_by": div.created_by,
            "folder_count": stats["folder_count"],
            "file_count": stats["file_count"],
            "user_count": stats["user_count"],
            "created_at": div.created_at,
            "updated_at": div.updated_at,
        }

    async def create_division(
        self,
        name: str,
        description: Optional[str] = None,
        created_by_id: Optional[int] = None,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> Division:
        # Check uniqueness
        existing = await self.db.execute(select(Division).where(Division.name == name))
        if existing.scalar_one_or_none():
            raise ConflictException(message=f"Division '{name}' already exists")

        division = Division(name=name, description=description, created_by=created_by_id)
        self.db.add(division)
        await self.db.flush()
        await self.db.refresh(division)

        await self.audit_service.log(
            action=AuditAction.CREATE_DIVISION,
            user_id=created_by_id,
            entity_type="division",
            entity_id=division.id,
            details={"name": name},
            ip_address=ip_address,
            user_agent=user_agent,
        )

        return division

    async def update_division(
        self,
        division_id: int,
        name: Optional[str] = None,
        description: Optional[str] = None,
        updated_by_id: Optional[int] = None,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> Division:
        result = await self.db.execute(
            select(Division).where(Division.id == division_id)
        )
        division = result.scalar_one_or_none()
        if not division:
            raise NotFoundException(message=f"Division with id {division_id} not found")

        changes = {}
        if name is not None and name != division.name:
            existing = await self.db.execute(
                select(Division).where(Division.name == name, Division.id != division_id)
            )
            if existing.scalar_one_or_none():
                raise ConflictException(message=f"Division '{name}' already exists")
            division.name = name
            changes["name"] = name

        if description is not None:
            division.description = description
            changes["description"] = description

        await self.db.flush()
        await self.db.refresh(division)

        await self.audit_service.log(
            action=AuditAction.UPDATE_DIVISION,
            user_id=updated_by_id,
            entity_type="division",
            entity_id=division.id,
            details=changes,
            ip_address=ip_address,
            user_agent=user_agent,
        )

        await invalidate_division_stats(division_id)
        return division

    async def delete_division(
        self,
        division_id: int,
        deleted_by_id: Optional[int] = None,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> None:
        result = await self.db.execute(
            select(Division).where(Division.id == division_id)
        )
        division = result.scalar_one_or_none()
        if not division:
            raise NotFoundException(message=f"Division with id {division_id} not found")

        # Check for existing folders/files
        folder_count = (await self.db.execute(
            select(func.count(Folder.id)).where(Folder.division_id == division_id)
        )).scalar() or 0

        file_count = (await self.db.execute(
            select(func.count(File.id)).where(File.division_id == division_id)
        )).scalar() or 0

        if folder_count > 0 or file_count > 0:
            raise BadRequestException(
                message=f"Cannot delete division '{division.name}' — "
                f"it contains {folder_count} folders and {file_count} files"
            )

        await self.audit_service.log(
            action=AuditAction.DELETE_DIVISION,
            user_id=deleted_by_id,
            entity_type="division",
            entity_id=division.id,
            details={"name": division.name},
            ip_address=ip_address,
            user_agent=user_agent,
        )

        await invalidate_division_stats(division_id)
        await self.db.delete(division)
        await self.db.flush()
