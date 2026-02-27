"""DMS Backend API - User Service (Business Logic)."""

from __future__ import annotations

from typing import List, Optional, Tuple

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cache import invalidate_user_cache
from app.core.exceptions import BadRequestException, ConflictException, NotFoundException
from app.core.security import hash_password
from app.models.audit_log import AuditAction
from app.models.user import User
from app.repositories.user_repo import UserRepository
from app.services.audit_service import AuditService


class UserService:
    """Business logic for user management (Superadmin only)."""

    def __init__(self, db: AsyncSession):
        self.db = db
        self.repo = UserRepository(db)
        self.audit_service = AuditService(db)

    async def list_users(
        self,
        page: int = 1,
        per_page: int = 20,
        division_id: Optional[int] = None,
        role_id: Optional[int] = None,
        is_active: Optional[bool] = None,
        search: Optional[str] = None,
        sort_by: str = "created_at",
        sort_order: str = "desc",
    ) -> Tuple[List[User], int]:
        return await self.repo.list_users(
            page=page,
            per_page=per_page,
            division_id=division_id,
            role_id=role_id,
            is_active=is_active,
            search=search,
            sort_by=sort_by,
            sort_order=sort_order,
        )

    async def get_user(self, user_id: int) -> User:
        user = await self.repo.get_by_id(user_id)
        if not user:
            raise NotFoundException(message=f"User with id {user_id} not found")
        return user

    async def create_user(
        self,
        username: str,
        email: str,
        password: str,
        full_name: str,
        role_id: int,
        division_id: Optional[int] = None,
        is_active: bool = True,
        created_by_id: Optional[int] = None,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> User:
        # Check uniqueness
        existing = await self.repo.get_by_username(username)
        if existing:
            raise ConflictException(message=f"Username '{username}' is already taken")

        existing = await self.repo.get_by_email(email)
        if existing:
            raise ConflictException(message=f"Email '{email}' is already registered")

        user = User(
            username=username,
            email=email,
            password_hash=hash_password(password),
            full_name=full_name,
            role_id=role_id,
            division_id=division_id,
            is_active=is_active,
        )
        user = await self.repo.create(user)

        await self.audit_service.log(
            action=AuditAction.CREATE_USER,
            user_id=created_by_id,
            entity_type="user",
            entity_id=user.id,
            details={"username": username, "email": email, "role_id": role_id},
            ip_address=ip_address,
            user_agent=user_agent,
        )

        return user

    async def update_user(
        self,
        user_id: int,
        full_name: Optional[str] = None,
        role_id: Optional[int] = None,
        division_id: Optional[int] = None,
        is_active: Optional[bool] = None,
        updated_by_id: Optional[int] = None,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> User:
        user = await self.get_user(user_id)
        changes = {}

        if full_name is not None:
            user.full_name = full_name
            changes["full_name"] = full_name
        if role_id is not None:
            user.role_id = role_id
            changes["role_id"] = role_id
        if division_id is not None:
            user.division_id = division_id
            changes["division_id"] = division_id
        if is_active is not None:
            user.is_active = is_active
            changes["is_active"] = is_active

        user = await self.repo.update(user)

        await self.audit_service.log(
            action=AuditAction.UPDATE_USER,
            user_id=updated_by_id,
            entity_type="user",
            entity_id=user.id,
            details=changes,
            ip_address=ip_address,
            user_agent=user_agent,
        )

        # Evict stale cache so the next request loads fresh data
        await invalidate_user_cache(user_id)

        return user

    async def delete_user(
        self,
        user_id: int,
        deleted_by_id: Optional[int] = None,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> User:
        """Soft-delete: set is_active=False."""
        user = await self.get_user(user_id)
        if user.id == deleted_by_id:
            raise BadRequestException(message="Cannot deactivate your own account")

        user.is_active = False
        user = await self.repo.update(user)

        await self.audit_service.log(
            action=AuditAction.DELETE_USER,
            user_id=deleted_by_id,
            entity_type="user",
            entity_id=user.id,
            details={"username": user.username},
            ip_address=ip_address,
            user_agent=user_agent,
        )

        # Evict cache — is_active=False must be visible on the next request
        await invalidate_user_cache(user_id)

        return user
