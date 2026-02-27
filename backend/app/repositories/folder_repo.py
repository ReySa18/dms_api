"""DMS Backend API - Folder Repository (Data Access Layer)."""

from __future__ import annotations

from typing import List, Optional

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.folder import Folder


class FolderRepository:
    """Data access layer for Folder operations."""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_by_id(self, folder_id: int) -> Optional[Folder]:
        result = await self.db.execute(
            select(Folder).where(Folder.id == folder_id)
        )
        return result.scalar_one_or_none()

    async def get_by_id_in_division(self, folder_id: int, division_id: int) -> Optional[Folder]:
        result = await self.db.execute(
            select(Folder).where(Folder.id == folder_id, Folder.division_id == division_id)
        )
        return result.scalar_one_or_none()

    async def list_folders(
        self,
        division_id: int,
        parent_folder_id: Optional[int] = None,
    ) -> List[Folder]:
        query = select(Folder).where(Folder.division_id == division_id)

        if parent_folder_id is not None:
            query = query.where(Folder.parent_folder_id == parent_folder_id)
        else:
            query = query.where(Folder.parent_folder_id.is_(None))

        query = query.order_by(Folder.name.asc())
        result = await self.db.execute(query)
        return list(result.scalars().all())

    async def get_children(self, folder_id: int) -> List[Folder]:
        result = await self.db.execute(
            select(Folder)
            .where(Folder.parent_folder_id == folder_id)
            .order_by(Folder.name.asc())
        )
        return list(result.scalars().all())

    async def get_all_descendants(self, folder_id: int) -> List[Folder]:
        """Recursively get all descendant folders."""
        descendants = []
        children = await self.get_children(folder_id)
        for child in children:
            descendants.append(child)
            child_descendants = await self.get_all_descendants(child.id)
            descendants.extend(child_descendants)
        return descendants

    async def check_name_exists(
        self, name: str, parent_folder_id: Optional[int], division_id: int, exclude_id: Optional[int] = None
    ) -> bool:
        query = select(Folder).where(
            Folder.name == name,
            Folder.division_id == division_id,
        )
        if parent_folder_id is not None:
            query = query.where(Folder.parent_folder_id == parent_folder_id)
        else:
            query = query.where(Folder.parent_folder_id.is_(None))

        if exclude_id is not None:
            query = query.where(Folder.id != exclude_id)

        result = await self.db.execute(query)
        return result.scalar_one_or_none() is not None

    async def create(self, folder: Folder) -> Folder:
        self.db.add(folder)
        await self.db.flush()
        await self.db.refresh(folder)
        return folder

    async def update(self, folder: Folder) -> Folder:
        await self.db.flush()
        await self.db.refresh(folder)
        return folder

    async def delete(self, folder: Folder) -> None:
        await self.db.delete(folder)
        await self.db.flush()

    async def count_by_division(self, division_id: int) -> int:
        result = await self.db.execute(
            select(func.count(Folder.id)).where(Folder.division_id == division_id)
        )
        return result.scalar() or 0
