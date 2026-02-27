"""DMS Backend API - ORM Models Package.

Exports Base class and all models for Alembic metadata discovery.
"""

from __future__ import annotations

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Base class for all ORM models."""
    pass


# Import all models so they register with Base.metadata
# This is required for Alembic to discover all tables
from app.models.role import Role  # noqa: E402, F401
from app.models.permission import Permission, role_permissions  # noqa: E402, F401
from app.models.division import Division  # noqa: E402, F401
from app.models.user import User  # noqa: E402, F401
from app.models.refresh_token import RefreshToken  # noqa: E402, F401
from app.models.folder import Folder  # noqa: E402, F401
from app.models.file import File  # noqa: E402, F401
from app.models.audit_log import AuditLog  # noqa: E402, F401
from app.models.notification import Notification  # noqa: E402, F401

__all__ = [
    "Base",
    "Role",
    "Permission",
    "role_permissions",
    "Division",
    "User",
    "RefreshToken",
    "Folder",
    "File",
    "AuditLog",
    "Notification",
]
