"""DMS Backend API - Audit Service (Business Logic)."""

from __future__ import annotations

import csv
import io
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BadRequestException, NotFoundException
from app.models.audit_log import AuditLog
from app.repositories.audit_repo import AuditRepository


class AuditService:
    """Business logic for audit logging. Called within the same DB transaction."""

    def __init__(self, db: AsyncSession):
        self.db = db
        self.repo = AuditRepository(db)

    async def log(
        self,
        action: str,
        user_id: Optional[int] = None,
        entity_type: Optional[str] = None,
        entity_id: Optional[int] = None,
        details: Optional[Dict[str, Any]] = None,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> AuditLog:
        """Create an audit log entry within the current transaction."""
        audit_log = AuditLog(
            user_id=user_id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            details=details,
            ip_address=ip_address,
            user_agent=user_agent,
        )
        return await self.repo.create(audit_log)

    async def get_log(self, log_id: int) -> AuditLog:
        log = await self.repo.get_by_id(log_id)
        if not log:
            raise NotFoundException(message=f"Audit log entry {log_id} not found")
        return log

    async def list_logs(
        self,
        page: int = 1,
        per_page: int = 20,
        user_id: Optional[int] = None,
        action: Optional[str] = None,
        entity_type: Optional[str] = None,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None,
    ) -> Tuple[List[AuditLog], int]:
        return await self.repo.list_logs(
            page=page,
            per_page=per_page,
            user_id=user_id,
            action=action,
            entity_type=entity_type,
            date_from=date_from,
            date_to=date_to,
        )

    async def export_csv(
        self,
        date_from: datetime,
        date_to: datetime,
    ) -> str:
        """Export audit logs as CSV. Max 30-day range."""
        # Validate range
        if (date_to - date_from).days > 30:
            raise BadRequestException(
                message="Export range cannot exceed 30 days"
            )

        logs = await self.repo.get_for_export(date_from, date_to)

        # Build CSV
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow([
            "ID", "User ID", "Action", "Entity Type", "Entity ID",
            "Details", "IP Address", "User Agent", "Created At"
        ])
        for log in logs:
            writer.writerow([
                log.id,
                log.user_id,
                log.action,
                log.entity_type,
                log.entity_id,
                str(log.details) if log.details else "",
                log.ip_address,
                log.user_agent,
                log.created_at.isoformat() if log.created_at else "",
            ])

        return output.getvalue()
