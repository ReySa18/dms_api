"""DMS Backend API - RBAC Permission Checking."""

from __future__ import annotations

from typing import Callable, List

from fastapi import Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import ForbiddenException


def require_permission(permission: str) -> Callable:
    """Create a FastAPI dependency that checks if the current user has a specific permission.

    Permission format: '{module}.{action}' e.g. 'file.upload', 'folder.create'.

    Superadmin roles (is_superadmin=True) bypass all permission checks.

    Usage:
        @router.post("/files/upload", dependencies=[Depends(require_permission("file.upload"))])
        async def upload_file(...):
            ...
    """

    async def _check_permission(
        current_user=Depends(_get_current_user_for_permission),
    ) -> None:
        # Import here to avoid circular imports
        from app.models.role import Role
        from app.models.permission import Permission, RolePermission

        # Superadmin bypasses all checks
        if current_user.role and current_user.role.is_superadmin:
            return

        # Check if user's role has the required permission
        if current_user.role:
            role_permissions = current_user.role.permissions
            module, action = permission.split(".", 1)
            for perm in role_permissions:
                if perm.module.lower() == module.lower() and perm.action.lower() == action.lower():
                    return

        raise ForbiddenException(
            message=f"Permission '{permission}' is required to perform this action."
        )

    return _check_permission


async def _get_current_user_for_permission(
    current_user=Depends(lambda: None),  # Placeholder, replaced at runtime
):
    """This is a placeholder that gets overridden by the actual get_current_user dependency.

    The actual implementation is in api/deps.py to avoid circular imports.
    """
    # This will be properly wired in api/deps.py
    return current_user
