"""DMS Backend API - Audit Log Endpoints."""



from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import StreamingResponse

from app.api.deps import CurrentUser, DbSession, require_permission
from app.schemas.common import Meta, PaginatedResponse, PaginationMeta, SingleResponse
from app.schemas.audit_log import AuditLogListResponse, AuditLogResponse
from app.services.audit_service import AuditService

router = APIRouter(prefix="/audit-logs", tags=["audit-logs"])


@router.get("", summary="List audit logs")
async def list_logs(
    request: Request, db: DbSession,
    page: int = Query(1, ge=1), per_page: int = Query(20, ge=1, le=100),
    user_id: Optional[int] = None, action: Optional[str] = None,
    entity_type: Optional[str] = None,
    date_from: Optional[datetime] = None, date_to: Optional[datetime] = None,
    _: None = Depends(require_permission("audit_log.browse")),
):
    service = AuditService(db)
    logs, total = await service.list_logs(
        page=page, per_page=per_page, user_id=user_id, action=action,
        entity_type=entity_type, date_from=date_from, date_to=date_to,
    )
    items = [AuditLogResponse.model_validate(log) for log in logs]
    total_pages = (total + per_page - 1) // per_page
    return PaginatedResponse(
        data=items,
        meta=PaginationMeta(page=page, per_page=per_page, total=total,
                            total_pages=total_pages,
                            request_id=getattr(request.state, "request_id", None)),
    )


@router.get("/export", summary="Export audit logs as CSV")
async def export_logs(
    request: Request, db: DbSession, current_user: CurrentUser,
    date_from: datetime = Query(...), date_to: datetime = Query(...),
    _: None = Depends(require_permission("audit_log.export")),
):
    from app.models.audit_log import AuditAction
    service = AuditService(db)
    # Log the export action
    await service.log(
        action=AuditAction.EXPORT_AUDIT_LOG,
        user_id=current_user.id,
        details={"date_from": date_from.isoformat(), "date_to": date_to.isoformat()},
    )
    csv_content = await service.export_csv(date_from, date_to)
    return StreamingResponse(
        iter([csv_content]),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename=audit_logs_{date_from.date()}_{date_to.date()}.csv"},
    )


@router.get("/{log_id}", summary="Single audit log detail")
async def get_log(
    request: Request, log_id: int, db: DbSession,
    _: None = Depends(require_permission("audit_log.browse")),
):
    service = AuditService(db)
    log = await service.get_log(log_id)
    resp = AuditLogResponse.model_validate(log)
    return SingleResponse(data=resp, meta=Meta(request_id=getattr(request.state, "request_id", None)))
