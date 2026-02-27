"""DMS Backend API - User Repository (Data Access Layer)."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import List, Optional, Tuple

from sqlalchemy import func, select, or_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.user import User


class UserRepository:
    """Data access layer for User operations."""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_by_id(self, user_id: int) -> Optional[User]:
        result = await self.db.execute(
            select(User)
            .options(selectinload(User.role), selectinload(User.division))
            .where(User.id == user_id)
        )
        return result.scalar_one_or_none()

    async def get_by_username(self, username: str) -> Optional[User]:
        result = await self.db.execute(
            select(User)
            .options(selectinload(User.role), selectinload(User.division))
            .where(User.username == username)
        )
        return result.scalar_one_or_none()

    async def get_by_email(self, email: str) -> Optional[User]:
        result = await self.db.execute(
            select(User)
            .options(selectinload(User.role), selectinload(User.division))
            .where(User.email == email)
        )
        return result.scalar_one_or_none()

    async def get_by_username_or_email(self, identifier: str) -> Optional[User]:
        result = await self.db.execute(
            select(User)
            .options(selectinload(User.role), selectinload(User.division))
            .where(or_(User.username == identifier, User.email == identifier))
        )
        return result.scalar_one_or_none()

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
        """List users with pagination and filters. Returns (users, total_count)."""
        query = select(User).options(selectinload(User.role), selectinload(User.division))

        # Apply filters
        if division_id is not None:
            query = query.where(User.division_id == division_id)
        if role_id is not None:
            query = query.where(User.role_id == role_id)
        if is_active is not None:
            query = query.where(User.is_active == is_active)
        if search:
            search_filter = f"%{search}%"
            query = query.where(
                or_(
                    User.username.ilike(search_filter),
                    User.email.ilike(search_filter),
                    User.full_name.ilike(search_filter),
                )
            )

        # Count total
        count_query = select(func.count()).select_from(query.subquery())
        total_result = await self.db.execute(count_query)
        total = total_result.scalar() or 0

        # Sorting
        sort_column = getattr(User, sort_by, User.created_at)
        if sort_order == "asc":
            query = query.order_by(sort_column.asc())
        else:
            query = query.order_by(sort_column.desc())

        # Pagination
        offset = (page - 1) * per_page
        query = query.offset(offset).limit(per_page)

        result = await self.db.execute(query)
        users = list(result.scalars().all())
        return users, total

    async def create(self, user: User) -> User:
        self.db.add(user)
        await self.db.flush()
        await self.db.refresh(user)
        return user

    async def update(self, user: User) -> User:
        await self.db.flush()
        await self.db.refresh(user)
        return user

    async def update_login_success(self, user: User) -> None:
        user.failed_login_attempts = 0
        user.locked_until = None
        user.last_login_at = datetime.now(timezone.utc)
        await self.db.flush()

    async def increment_failed_login(self, user: User) -> None:
        user.failed_login_attempts += 1
        await self.db.flush()

    async def lock_account(self, user: User, locked_until: datetime) -> None:
        user.locked_until = locked_until
        await self.db.flush()

    async def get_superadmins_in_division(self, division_id: int) -> List[User]:
        """Get all active superadmin users in a specific division."""
        from app.models.role import Role

        result = await self.db.execute(
            select(User)
            .join(User.role)
            .where(
                User.division_id == division_id,
                User.is_active == True,  # noqa: E712
                Role.is_superadmin == True,  # noqa: E712
            )
        )
        return list(result.scalars().all())
