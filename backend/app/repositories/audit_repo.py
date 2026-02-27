"""DMS Backend API - Audit Log Repository (Data Access Layer)."""

from __future__ import annotations

from datetime import datetime
from typing import List, Optional, Tuple

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.audit_log import AuditLog


class AuditRepository:
    """Data access layer for Audit Log operations. Append-only."""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def create(self, audit_log: AuditLog) -> AuditLog:
        self.db.add(audit_log)
        await self.db.flush()
        return audit_log

    async def get_by_id(self, log_id: int) -> Optional[AuditLog]:
        result = await self.db.execute(
            select(AuditLog).where(AuditLog.id == log_id)
        )
        return result.scalar_one_or_none()

    async def list_logs(
        self,
        page: int = 1,
        per_page: int = 20,
        user_id: Optional[int] = None,
        action: Optional[str] = None,
        entity_type: Optional[str] = None,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None,
        sort_order: str = "desc",
    ) -> Tuple[List[AuditLog], int]:
        query = select(AuditLog)

        if user_id is not None:
            query = query.where(AuditLog.user_id == user_id)
        if action:
            query = query.where(AuditLog.action == action)
        if entity_type:
            query = query.where(AuditLog.entity_type == entity_type)
        if date_from:
            query = query.where(AuditLog.created_at >= date_from)
        if date_to:
            query = query.where(AuditLog.created_at <= date_to)

        # Count
        count_query = select(func.count()).select_from(query.subquery())
        total_result = await self.db.execute(count_query)
        total = total_result.scalar() or 0

        # Sort
        if sort_order == "asc":
            query = query.order_by(AuditLog.created_at.asc())
        else:
            query = query.order_by(AuditLog.created_at.desc())

        # Paginate
        offset = (page - 1) * per_page
        query = query.offset(offset).limit(per_page)

        result = await self.db.execute(query)
        return list(result.scalars().all()), total

    async def get_for_export(
        self,
        date_from: datetime,
        date_to: datetime,
    ) -> List[AuditLog]:
        """Get audit logs for CSV export with max 30-day range."""
        result = await self.db.execute(
            select(AuditLog)
            .where(
                AuditLog.created_at >= date_from,
                AuditLog.created_at <= date_to,
            )
            .order_by(AuditLog.created_at.desc())
        )
        return list(result.scalars().all())
