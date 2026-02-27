"""DMS Backend API - File Repository (Data Access Layer)."""

from __future__ import annotations

from typing import List, Optional, Tuple

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.file import File


class FileRepository:
    """Data access layer for File operations."""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_by_id(self, file_id: int) -> Optional[File]:
        result = await self.db.execute(
            select(File)
            .options(selectinload(File.uploader), selectinload(File.approver))
            .where(File.id == file_id)
        )
        return result.scalar_one_or_none()

    async def get_by_id_in_division(self, file_id: int, division_id: int) -> Optional[File]:
        result = await self.db.execute(
            select(File)
            .options(selectinload(File.uploader), selectinload(File.approver))
            .where(File.id == file_id, File.division_id == division_id)
        )
        return result.scalar_one_or_none()

    async def check_duplicate(self, checksum: str, folder_id: int) -> Optional[File]:
        """Check if a file with same checksum exists in the same folder."""
        result = await self.db.execute(
            select(File).where(File.checksum == checksum, File.folder_id == folder_id)
        )
        return result.scalar_one_or_none()

    async def list_files(
        self,
        division_id: int,
        page: int = 1,
        per_page: int = 20,
        folder_id: Optional[int] = None,
        status: Optional[str] = None,
        file_type: Optional[str] = None,
        search: Optional[str] = None,
        sort_by: str = "created_at",
        sort_order: str = "desc",
    ) -> Tuple[List[File], int]:
        query = (
            select(File)
            .options(selectinload(File.uploader), selectinload(File.approver))
            .where(File.division_id == division_id)
        )

        if folder_id is not None:
            query = query.where(File.folder_id == folder_id)
        if status:
            query = query.where(File.status == status)
        if file_type:
            query = query.where(File.file_type == file_type.upper())
        if search:
            query = query.where(File.name.ilike(f"%{search}%"))

        # Count
        count_query = select(func.count()).select_from(query.subquery())
        total_result = await self.db.execute(count_query)
        total = total_result.scalar() or 0

        # Sort
        sort_column = getattr(File, sort_by, File.created_at)
        if sort_order == "asc":
            query = query.order_by(sort_column.asc())
        else:
            query = query.order_by(sort_column.desc())

        # Paginate
        offset = (page - 1) * per_page
        query = query.offset(offset).limit(per_page)

        result = await self.db.execute(query)
        return list(result.scalars().all()), total

    async def get_pending_files(
        self, division_id: int, page: int = 1, per_page: int = 20
    ) -> Tuple[List[File], int]:
        return await self.list_files(
            division_id=division_id, page=page, per_page=per_page, status="pending"
        )

    async def get_recent_files(self, division_id: int, limit: int = 20) -> List[File]:
        result = await self.db.execute(
            select(File)
            .options(selectinload(File.uploader))
            .where(File.division_id == division_id)
            .order_by(File.created_at.desc())
            .limit(limit)
        )
        return list(result.scalars().all())

    async def get_user_files(
        self, user_id: int, page: int = 1, per_page: int = 20
    ) -> Tuple[List[File], int]:
        query = (
            select(File)
            .options(selectinload(File.uploader))
            .where(File.uploaded_by == user_id)
        )

        count_query = select(func.count()).select_from(query.subquery())
        total_result = await self.db.execute(count_query)
        total = total_result.scalar() or 0

        query = query.order_by(File.created_at.desc())
        offset = (page - 1) * per_page
        query = query.offset(offset).limit(per_page)

        result = await self.db.execute(query)
        return list(result.scalars().all()), total

    async def search_files(
        self, division_id: int, filename: str, page: int = 1, per_page: int = 20
    ) -> Tuple[List[File], int]:
        return await self.list_files(
            division_id=division_id, page=page, per_page=per_page, search=filename
        )

    async def create(self, file: File) -> File:
        self.db.add(file)
        await self.db.flush()
        await self.db.refresh(file)
        return file

    async def update(self, file: File) -> File:
        await self.db.flush()
        await self.db.refresh(file)
        return file

    async def delete(self, file: File) -> None:
        await self.db.delete(file)
        await self.db.flush()

    async def get_approval_history(
        self,
        division_id: Optional[int] = None,
        page: int = 1,
        per_page: int = 20,
        status: Optional[str] = None,
    ) -> Tuple[List[File], int]:
        query = (
            select(File)
            .options(selectinload(File.uploader), selectinload(File.approver))
            .where(File.status.in_(["approved", "rejected"]))
        )

        if division_id:
            query = query.where(File.division_id == division_id)
        if status:
            query = query.where(File.status == status)

        count_query = select(func.count()).select_from(query.subquery())
        total_result = await self.db.execute(count_query)
        total = total_result.scalar() or 0

        query = query.order_by(File.approved_at.desc().nulls_last())
        offset = (page - 1) * per_page
        query = query.offset(offset).limit(per_page)

        result = await self.db.execute(query)
        return list(result.scalars().all()), total
