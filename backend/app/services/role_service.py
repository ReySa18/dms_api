"""DMS Backend API - Role Service (Business Logic)."""

from __future__ import annotations

from typing import List, Optional, Tuple

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.cache import (
    get_cached_permissions,
    invalidate_permissions_cache,
    invalidate_user_cache,
    set_cached_permissions,
)
from app.core.exceptions import BadRequestException, ConflictException, NotFoundException
from app.models.audit_log import AuditAction
from app.models.permission import Permission
from app.models.role import Role
from app.models.user import User
from app.services.audit_service import AuditService


class RoleService:
    """Business logic for role and permission management."""

    def __init__(self, db: AsyncSession):
        self.db = db
        self.audit_service = AuditService(db)

    async def list_roles(self) -> List[dict]:
        result = await self.db.execute(
            select(Role).options(selectinload(Role.permissions)).order_by(Role.name.asc())
        )
        roles = result.scalars().all()

        role_list = []
        for role in roles:
            # Count users assigned to this role
            count_result = await self.db.execute(
                select(func.count(User.id)).where(User.role_id == role.id)
            )
            user_count = count_result.scalar() or 0

            role_list.append({
                "id": role.id,
                "name": role.name,
                "description": role.description,
                "is_superadmin": role.is_superadmin,
                "user_count": user_count,
                "created_at": role.created_at,
            })

        return role_list

    async def get_role(self, role_id: int) -> Role:
        result = await self.db.execute(
            select(Role).options(selectinload(Role.permissions)).where(Role.id == role_id)
        )
        role = result.scalar_one_or_none()
        if not role:
            raise NotFoundException(message=f"Role with id {role_id} not found")
        return role

    async def create_role(
        self,
        name: str,
        description: Optional[str] = None,
        is_superadmin: bool = False,
        permission_ids: Optional[List[int]] = None,
        created_by_id: Optional[int] = None,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> Role:
        # Check uniqueness
        existing = await self.db.execute(select(Role).where(Role.name == name))
        if existing.scalar_one_or_none():
            raise ConflictException(message=f"Role '{name}' already exists")

        role = Role(name=name, description=description, is_superadmin=is_superadmin)

        # Assign permissions
        if permission_ids:
            result = await self.db.execute(
                select(Permission).where(Permission.id.in_(permission_ids))
            )
            permissions = list(result.scalars().all())
            role.permissions = permissions

        self.db.add(role)
        await self.db.flush()
        await self.db.refresh(role)

        await self.audit_service.log(
            action=AuditAction.CREATE_ROLE,
            user_id=created_by_id,
            entity_type="role",
            entity_id=role.id,
            details={"name": name, "permission_ids": permission_ids},
            ip_address=ip_address,
            user_agent=user_agent,
        )

        # New role has no users yet — only invalidate permissions list cache
        await invalidate_permissions_cache()

        return role

    async def update_role(
        self,
        role_id: int,
        name: Optional[str] = None,
        description: Optional[str] = None,
        permission_ids: Optional[List[int]] = None,
        updated_by_id: Optional[int] = None,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> Role:
        role = await self.get_role(role_id)
        changes = {}

        if name is not None and name != role.name:
            existing = await self.db.execute(select(Role).where(Role.name == name, Role.id != role_id))
            if existing.scalar_one_or_none():
                raise ConflictException(message=f"Role '{name}' already exists")
            role.name = name
            changes["name"] = name

        if description is not None:
            role.description = description
            changes["description"] = description

        if permission_ids is not None:
            result = await self.db.execute(
                select(Permission).where(Permission.id.in_(permission_ids))
            )
            permissions = list(result.scalars().all())
            role.permissions = permissions
            changes["permission_ids"] = permission_ids

        await self.db.flush()
        await self.db.refresh(role)

        await self.audit_service.log(
            action=AuditAction.UPDATE_ROLE,
            user_id=updated_by_id,
            entity_type="role",
            entity_id=role.id,
            details=changes,
            ip_address=ip_address,
            user_agent=user_agent,
        )

        # Invalidate permissions list + evict all users who carry this role
        await self._invalidate_role_caches(role_id)

        return role

    async def delete_role(
        self,
        role_id: int,
        deleted_by_id: Optional[int] = None,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> None:
        role = await self.get_role(role_id)

        # Check if users are assigned
        count_result = await self.db.execute(
            select(func.count(User.id)).where(User.role_id == role_id)
        )
        user_count = count_result.scalar() or 0

        if user_count > 0:
            raise BadRequestException(
                message=f"Cannot delete role '{role.name}' — {user_count} users are still assigned"
            )

        await self.audit_service.log(
            action=AuditAction.DELETE_ROLE,
            user_id=deleted_by_id,
            entity_type="role",
            entity_id=role.id,
            details={"name": role.name},
            ip_address=ip_address,
            user_agent=user_agent,
        )

        await self.db.delete(role)
        await self.db.flush()

        # Invalidate permissions list (no users to evict — delete is blocked when users exist)
        await invalidate_permissions_cache()

    async def list_permissions(self) -> List[Permission]:
        """Return all Permission records, served from cache when available."""
        cached = await get_cached_permissions()
        if cached is not None:
            # Reconstruct lightweight Permission instances from cached dicts
            return [
                Permission(
                    id=p["id"],
                    module=p["module"],
                    action=p["action"],
                    description=p.get("description"),
                )
                for p in cached
            ]

        result = await self.db.execute(
            select(Permission).order_by(Permission.module.asc(), Permission.action.asc())
        )
        permissions = list(result.scalars().all())

        # Serialize and cache
        await set_cached_permissions(
            [
                {"id": p.id, "module": p.module, "action": p.action, "description": p.description}
                for p in permissions
            ]
        )

        return permissions

    # ── Private helpers ───────────────────────────────────────────────────────

    async def _invalidate_role_caches(self, role_id: int) -> None:
        """Evict permissions list + user caches for all users assigned to this role."""
        await invalidate_permissions_cache()

        # Collect IDs of affected users (scalar-only query — lightweight)
        result = await self.db.execute(
            select(User.id).where(User.role_id == role_id)
        )
        affected_user_ids: List[int] = list(result.scalars().all())
        for uid in affected_user_ids:
            await invalidate_user_cache(uid)
