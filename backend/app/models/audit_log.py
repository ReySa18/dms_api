"""DMS Backend API - Audit Log ORM Model."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, Optional

from sqlalchemy import DateTime, ForeignKey, Integer, JSON, String, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.asyncio import AsyncAttrs
from sqlalchemy.orm import Mapped, mapped_column

from app.models import Base

# JSON on SQLite, JSONB on PostgreSQL
JSONType = JSON().with_variant(JSONB, "postgresql")


# Audit action constants
class AuditAction:
    LOGIN = "LOGIN"
    LOGOUT = "LOGOUT"
    LOGIN_FAILED = "LOGIN_FAILED"
    ACCOUNT_LOCKED = "ACCOUNT_LOCKED"
    CREATE_USER = "CREATE_USER"
    UPDATE_USER = "UPDATE_USER"
    DELETE_USER = "DELETE_USER"
    CREATE_ROLE = "CREATE_ROLE"
    UPDATE_ROLE = "UPDATE_ROLE"
    DELETE_ROLE = "DELETE_ROLE"
    CREATE_DIVISION = "CREATE_DIVISION"
    UPDATE_DIVISION = "UPDATE_DIVISION"
    DELETE_DIVISION = "DELETE_DIVISION"
    CREATE_FOLDER = "CREATE_FOLDER"
    UPDATE_FOLDER = "UPDATE_FOLDER"
    DELETE_FOLDER = "DELETE_FOLDER"
    UPLOAD_FILE = "UPLOAD_FILE"
    UPDATE_FILE = "UPDATE_FILE"
    DELETE_FILE = "DELETE_FILE"
    APPROVE_FILE = "APPROVE_FILE"
    REJECT_FILE = "REJECT_FILE"
    EXPORT_AUDIT_LOG = "EXPORT_AUDIT_LOG"


class AuditLog(AsyncAttrs, Base):
    """Immutable activity log — append-only, no UPDATE/DELETE at application level.

    Records all significant system events with full context for compliance and tracing.
    """

    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    action: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    entity_type: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    entity_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    details: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSONType, nullable=True)
    ip_address: Mapped[Optional[str]] = mapped_column(String(45), nullable=True)
    user_agent: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )

    def __repr__(self) -> str:
        return f"<AuditLog(id={self.id}, action='{self.action}', entity_type='{self.entity_type}')>"
