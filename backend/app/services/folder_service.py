"""DMS Backend API - Folder Service (Business Logic)."""

from __future__ import annotations

from typing import Dict, List, Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BadRequestException, ConflictException, NotFoundException
from app.models.audit_log import AuditAction
from app.models.folder import Folder
from app.repositories.folder_repo import FolderRepository
from app.repositories.file_repo import FileRepository
from app.services.audit_service import AuditService


class FolderService:
    """Business logic for folder management with hierarchy support."""

    def __init__(self, db: AsyncSession):
        self.db = db
        self.repo = FolderRepository(db)
        self.file_repo = FileRepository(db)
        self.audit_service = AuditService(db)

    async def list_folders(
        self, division_id: int, parent_folder_id: Optional[int] = None
    ) -> List[Folder]:
        return await self.repo.list_folders(division_id, parent_folder_id)

    async def get_folder(self, folder_id: int, division_id: int) -> Folder:
        folder = await self.repo.get_by_id_in_division(folder_id, division_id)
        if not folder:
            raise NotFoundException(message=f"Folder with id {folder_id} not found")
        return folder

    async def create_folder(
        self,
        name: str,
        division_id: int,
        created_by: int,
        description: Optional[str] = None,
        parent_folder_id: Optional[int] = None,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> Folder:
        # Validate parent exists and belongs to same division
        parent_path = ""
        if parent_folder_id is not None:
            parent = await self.repo.get_by_id_in_division(parent_folder_id, division_id)
            if not parent:
                raise NotFoundException(message="Parent folder not found in this division")
            parent_path = parent.path

        # Check name uniqueness
        if await self.repo.check_name_exists(name, parent_folder_id, division_id):
            raise ConflictException(
                message=f"Folder '{name}' already exists in this location"
            )

        # Compute path
        path = f"{parent_path}/{name}" if parent_path else f"/{name}"

        folder = Folder(
            name=name,
            description=description,
            division_id=division_id,
            parent_folder_id=parent_folder_id,
            path=path,
            created_by=created_by,
        )
        folder = await self.repo.create(folder)

        await self.audit_service.log(
            action=AuditAction.CREATE_FOLDER,
            user_id=created_by,
            entity_type="folder",
            entity_id=folder.id,
            details={"name": name, "path": path, "division_id": division_id},
            ip_address=ip_address,
            user_agent=user_agent,
        )

        return folder

    async def update_folder(
        self,
        folder_id: int,
        division_id: int,
        updated_by: int,
        name: Optional[str] = None,
        description: Optional[str] = None,
        parent_folder_id: Optional[int] = None,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> Folder:
        folder = await self.get_folder(folder_id, division_id)
        changes = {}
        needs_path_update = False

        if name is not None and name != folder.name:
            target_parent = parent_folder_id if parent_folder_id is not None else folder.parent_folder_id
            if await self.repo.check_name_exists(name, target_parent, division_id, exclude_id=folder_id):
                raise ConflictException(
                    message=f"Folder '{name}' already exists in the target location"
                )
            folder.name = name
            changes["name"] = name
            needs_path_update = True

        if description is not None:
            folder.description = description
            changes["description"] = description

        if parent_folder_id is not None and parent_folder_id != folder.parent_folder_id:
            if parent_folder_id == folder_id:
                raise BadRequestException(message="Cannot move folder into itself")
            descendants = await self.repo.get_all_descendants(folder_id)
            if any(d.id == parent_folder_id for d in descendants):
                raise BadRequestException(message="Cannot move folder into its own descendant")

            new_parent = await self.repo.get_by_id_in_division(parent_folder_id, division_id)
            if not new_parent:
                raise NotFoundException(message="Target parent folder not found in this division")

            folder.parent_folder_id = parent_folder_id
            changes["parent_folder_id"] = parent_folder_id
            needs_path_update = True

        if needs_path_update:
            await self._update_paths(folder)

        folder = await self.repo.update(folder)

        await self.audit_service.log(
            action=AuditAction.UPDATE_FOLDER,
            user_id=updated_by,
            entity_type="folder",
            entity_id=folder.id,
            details=changes,
            ip_address=ip_address,
            user_agent=user_agent,
        )

        return folder

    async def delete_folder(
        self,
        folder_id: int,
        division_id: int,
        deleted_by: int,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> None:
        folder = await self.get_folder(folder_id, division_id)
        descendants = await self.repo.get_all_descendants(folder_id)

        for desc in reversed(descendants):
            await self.db.delete(desc)
        await self.repo.delete(folder)

        await self.audit_service.log(
            action=AuditAction.DELETE_FOLDER,
            user_id=deleted_by,
            entity_type="folder",
            entity_id=folder_id,
            details={"name": folder.name, "path": folder.path, "descendants_deleted": len(descendants)},
            ip_address=ip_address,
            user_agent=user_agent,
        )

    async def get_tree(self, folder_id: int, division_id: int) -> Dict:
        folder = await self.get_folder(folder_id, division_id)
        return await self._build_tree_node(folder)

    async def get_contents(self, folder_id: int, division_id: int) -> Dict:
        folder = await self.get_folder(folder_id, division_id)
        children = await self.repo.get_children(folder_id)
        files, _ = await self.file_repo.list_files(
            division_id=division_id, folder_id=folder_id, per_page=1000
        )
        return {"folder": folder, "subfolders": children, "files": files}

    async def _build_tree_node(self, folder: Folder) -> Dict:
        children = await self.repo.get_children(folder.id)
        child_nodes = [await self._build_tree_node(c) for c in children]
        return {"id": folder.id, "name": folder.name, "path": folder.path, "children": child_nodes}

    async def _update_paths(self, folder: Folder) -> None:
        if folder.parent_folder_id:
            parent = await self.repo.get_by_id(folder.parent_folder_id)
            parent_path = parent.path if parent else ""
        else:
            parent_path = ""

        folder.path = f"{parent_path}/{folder.name}"

        descendants = await self.repo.get_all_descendants(folder.id)
        for desc in descendants:
            if desc.parent_folder_id:
                desc_parent = await self.repo.get_by_id(desc.parent_folder_id)
                desc_parent_path = desc_parent.path if desc_parent else ""
            else:
                desc_parent_path = ""
            desc.path = f"{desc_parent_path}/{desc.name}"
