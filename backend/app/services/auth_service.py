"""DMS Backend API - Auth Service (Business Logic)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Dict, Optional, Tuple

import structlog
from jose import JWTError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.config import get_settings
from app.core.exceptions import (
    AccountLockedException,
    BadRequestException,
    UnauthorizedException,
)
from app.core.security import (
    create_access_token,
    create_refresh_token,
    hash_password,
    hash_refresh_token,
    verify_password,
    verify_token,
)
from app.models.audit_log import AuditAction
from app.models.refresh_token import RefreshToken
from app.models.user import User
from app.repositories.user_repo import UserRepository
from app.services.audit_service import AuditService

logger = structlog.get_logger()
settings = get_settings()

# Lockout configuration
MAX_FAILED_ATTEMPTS = 5
LOCKOUT_DURATION_MINUTES = 15


class AuthService:
    """Business logic for authentication and token management."""

    def __init__(self, db: AsyncSession):
        self.db = db
        self.user_repo = UserRepository(db)
        self.audit_service = AuditService(db)

    async def login(
        self,
        username: str,
        password: str,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> Tuple[str, str, int]:
        """Authenticate user and return (access_token, refresh_token, expires_in).

        Handles lockout checking, failed attempt tracking, and audit logging.
        """
        user = await self.user_repo.get_by_username_or_email(username)

        if not user:
            # Log failed attempt even for non-existent users (same timing)
            await self.audit_service.log(
                action=AuditAction.LOGIN_FAILED,
                details={"username": username, "reason": "user_not_found"},
                ip_address=ip_address,
                user_agent=user_agent,
            )
            raise UnauthorizedException(message="Invalid username or password")

        if not user.is_active:
            raise UnauthorizedException(message="Account is disabled")

        # Check lockout
        if user.locked_until and user.locked_until > datetime.now(timezone.utc):
            remaining = int((user.locked_until - datetime.now(timezone.utc)).total_seconds())
            await self.audit_service.log(
                action=AuditAction.LOGIN_FAILED,
                user_id=user.id,
                details={"reason": "account_locked", "retry_after": remaining},
                ip_address=ip_address,
                user_agent=user_agent,
            )
            raise AccountLockedException(
                retry_after=remaining,
                message=f"Account is locked. Try again in {remaining} seconds.",
            )

        # Verify password
        if not verify_password(password, user.password_hash):
            await self.user_repo.increment_failed_login(user)

            # Lock account after MAX_FAILED_ATTEMPTS
            if user.failed_login_attempts + 1 >= MAX_FAILED_ATTEMPTS:
                locked_until = datetime.now(timezone.utc) + timedelta(minutes=LOCKOUT_DURATION_MINUTES)
                await self.user_repo.lock_account(user, locked_until)
                await self.audit_service.log(
                    action=AuditAction.ACCOUNT_LOCKED,
                    user_id=user.id,
                    entity_type="user",
                    entity_id=user.id,
                    details={"locked_until": locked_until.isoformat()},
                    ip_address=ip_address,
                    user_agent=user_agent,
                )
                logger.warning("account_locked", user_id=user.id, username=user.username)

            await self.audit_service.log(
                action=AuditAction.LOGIN_FAILED,
                user_id=user.id,
                details={"reason": "invalid_password", "attempts": user.failed_login_attempts + 1},
                ip_address=ip_address,
                user_agent=user_agent,
            )
            raise UnauthorizedException(message="Invalid username or password")

        # Successful login — reset counters
        await self.user_repo.update_login_success(user)

        # Create tokens
        token_data = {
            "sub": str(user.id),
            "role_id": user.role_id,
            "division_id": user.division_id,
        }
        access_token = create_access_token(token_data)
        refresh_token = create_refresh_token(token_data)
        expires_in = settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60

        # Store refresh token hash
        rt_hash = hash_refresh_token(refresh_token)
        rt_record = RefreshToken(
            user_id=user.id,
            token_hash=rt_hash,
            expires_at=datetime.now(timezone.utc) + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
            ip_address=ip_address,
            user_agent=user_agent,
        )
        self.db.add(rt_record)

        # Audit log
        await self.audit_service.log(
            action=AuditAction.LOGIN,
            user_id=user.id,
            entity_type="user",
            entity_id=user.id,
            ip_address=ip_address,
            user_agent=user_agent,
        )

        logger.info("user_logged_in", user_id=user.id, username=user.username)
        return access_token, refresh_token, expires_in

    async def logout(
        self,
        refresh_token: str,
        user_id: int,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> None:
        """Revoke a refresh token."""
        rt_hash = hash_refresh_token(refresh_token)
        result = await self.db.execute(
            select(RefreshToken).where(
                RefreshToken.token_hash == rt_hash,
                RefreshToken.user_id == user_id,
            )
        )
        rt = result.scalar_one_or_none()
        if rt:
            rt.revoked = True
            await self.db.flush()

        await self.audit_service.log(
            action=AuditAction.LOGOUT,
            user_id=user_id,
            entity_type="user",
            entity_id=user_id,
            ip_address=ip_address,
            user_agent=user_agent,
        )

    async def refresh_access_token(
        self,
        refresh_token_str: str,
        ip_address: Optional[str] = None,
    ) -> Tuple[str, int]:
        """Validate refresh token and issue new access token. Returns (access_token, expires_in)."""
        try:
            payload = verify_token(refresh_token_str, expected_type="refresh")
        except JWTError:
            raise UnauthorizedException(message="Invalid or expired refresh token")

        user_id = int(payload["sub"])

        # Check if refresh token is revoked
        rt_hash = hash_refresh_token(refresh_token_str)
        result = await self.db.execute(
            select(RefreshToken).where(
                RefreshToken.token_hash == rt_hash,
                RefreshToken.revoked == False,  # noqa: E712
            )
        )
        rt = result.scalar_one_or_none()
        if not rt:
            raise UnauthorizedException(message="Refresh token has been revoked")

        # Load user
        user = await self.user_repo.get_by_id(user_id)
        if not user or not user.is_active:
            raise UnauthorizedException(message="User account is disabled")

        # Issue new access token
        token_data = {
            "sub": str(user.id),
            "role_id": user.role_id,
            "division_id": user.division_id,
        }
        access_token = create_access_token(token_data)
        expires_in = settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60

        return access_token, expires_in

    async def change_password(
        self,
        user_id: int,
        current_password: str,
        new_password: str,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> None:
        """Change user's own password."""
        user = await self.user_repo.get_by_id(user_id)
        if not user:
            raise UnauthorizedException(message="User not found")

        if not verify_password(current_password, user.password_hash):
            raise BadRequestException(message="Current password is incorrect")

        user.password_hash = hash_password(new_password)
        await self.db.flush()

        await self.audit_service.log(
            action="CHANGE_PASSWORD",
            user_id=user_id,
            entity_type="user",
            entity_id=user_id,
            ip_address=ip_address,
            user_agent=user_agent,
        )
