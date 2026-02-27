"""DMS Backend API - API Dependencies (get_db, get_current_user, require_permission)."""

from __future__ import annotations

from typing import Annotated, Callable, Optional

from fastapi import Depends, Request
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ForbiddenException, UnauthorizedException
from app.database import get_db
from app.models.user import User
from app.repositories.user_repo import UserRepository

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login", auto_error=False)

# Type alias for dependency injection
DbSession = Annotated[AsyncSession, Depends(get_db)]


async def get_current_user(
    token: Annotated[Optional[str], Depends(oauth2_scheme)],
    db: DbSession,
) -> User:
    """Decode JWT and return the authenticated user.

    Cache strategy:
    - HIT  → reconstruct detached User from Redis (0 DB queries)
    - MISS → load from DB (9 queries), populate cache, return ORM User
    """
    if not token:
        raise UnauthorizedException(message="Authentication required")

    from app.core.security import verify_token

    try:
        payload = verify_token(token, expected_type="access")
    except JWTError:
        raise UnauthorizedException(message="Invalid or expired access token")

    user_id = payload.get("sub")
    if not user_id:
        raise UnauthorizedException(message="Invalid token payload")

    uid = int(user_id)

    # ── Cache read ────────────────────────────────────────────────────────────
    from app.core.cache import get_cached_user, set_cached_user

    cached = await get_cached_user(uid)
    if cached is not None:
        if not cached.is_active:
            raise UnauthorizedException(message="Account is disabled")
        return cached  # type: ignore[return-value]

    # ── Cache miss: load from DB ──────────────────────────────────────────────
    user_repo = UserRepository(db)
    user = await user_repo.get_by_id(uid)
    if not user:
        raise UnauthorizedException(message="User not found")
    if not user.is_active:
        raise UnauthorizedException(message="Account is disabled")

    # Populate cache for subsequent requests within the TTL window
    await set_cached_user(user)

    return user


# Type alias for current user dependency
CurrentUser = Annotated[User, Depends(get_current_user)]


def require_permission(permission: str) -> Callable:
    """Create a FastAPI dependency that checks RBAC permissions.

    Usage:
        @router.post("/endpoint", dependencies=[Depends(require_permission("file.upload"))])
    """
    async def _check(current_user: CurrentUser) -> None:
        # Superadmin bypass
        if current_user.role and current_user.role.is_superadmin:
            return

        if current_user.role:
            module, action = permission.split(".", 1)
            for perm in current_user.role.permissions:
                if (
                    perm.module.lower() == module.lower()
                    and perm.action.lower() == action.lower()
                ):
                    return

        raise ForbiddenException(
            message=f"Permission '{permission}' required"
        )

    return _check


def get_client_ip(request: Request) -> str:
    """Extract client IP from request."""
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def get_user_agent(request: Request) -> str:
    """Extract user agent from request."""
    return request.headers.get("User-Agent", "unknown")
