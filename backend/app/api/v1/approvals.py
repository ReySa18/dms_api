"""DMS Backend API - Approval Endpoints."""



from typing import Optional

from fastapi import APIRouter, Depends, Query, Request

from app.api.deps import CurrentUser, DbSession, get_client_ip, get_user_agent, require_permission
from app.schemas.common import Meta, PaginatedResponse, PaginationMeta, SingleResponse
from app.schemas.file import ApprovalResponse, RejectionRequest
from app.services.approval_service import ApprovalService

router = APIRouter(prefix="/approvals", tags=["approvals"])


@router.get("/pending", summary="Pending files for approval")
async def pending(
    request: Request, current_user: CurrentUser, db: DbSession,
    page: int = Query(1, ge=1), per_page: int = Query(20, ge=1, le=100),
    _: None = Depends(require_permission("file.approve")),
):
    service = ApprovalService(db)
    files, total = await service.get_pending(current_user.division_id, page, per_page)
    items = [
        {"id": f.id, "name": f.name, "file_type": f.file_type, "file_size": f.file_size,
         "uploaded_by": f.uploaded_by,
         "uploader_name": f.uploader.full_name if f.uploader else None,
         "created_at": f.created_at.isoformat() if f.created_at else None}
        for f in files
    ]
    total_pages = (total + per_page - 1) // per_page
    return PaginatedResponse(
        data=items,
        meta=PaginationMeta(page=page, per_page=per_page, total=total,
                            total_pages=total_pages,
                            request_id=getattr(request.state, "request_id", None)),
    )


@router.post("/{file_id}/approve", summary="Approve file")
async def approve(
    request: Request, file_id: int, current_user: CurrentUser,
    db: DbSession, _: None = Depends(require_permission("file.approve")),
):
    service = ApprovalService(db)
    file = await service.approve(
        file_id=file_id, approver_id=current_user.id,
        approver_name=current_user.full_name,
        ip_address=get_client_ip(request), user_agent=get_user_agent(request),
    )
    resp = ApprovalResponse(
        id=file.id, name=file.name, status=file.status,
        approved_by=file.approved_by, approved_at=file.approved_at,
    )
    return SingleResponse(data=resp, meta=Meta(request_id=getattr(request.state, "request_id", None)))


@router.post("/{file_id}/reject", summary="Reject file")
async def reject(
    request: Request, file_id: int, body: RejectionRequest,
    current_user: CurrentUser, db: DbSession,
    _: None = Depends(require_permission("file.approve")),
):
    service = ApprovalService(db)
    file = await service.reject(
        file_id=file_id, reason=body.reason,
        approver_id=current_user.id, approver_name=current_user.full_name,
        ip_address=get_client_ip(request), user_agent=get_user_agent(request),
    )
    resp = ApprovalResponse(
        id=file.id, name=file.name, status=file.status,
        approved_by=file.approved_by, approved_at=file.approved_at,
        rejection_reason=file.rejection_reason,
    )
    return SingleResponse(data=resp, meta=Meta(request_id=getattr(request.state, "request_id", None)))


@router.get("/history", summary="Approval history")
async def history(
    request: Request, current_user: CurrentUser, db: DbSession,
    page: int = Query(1, ge=1), per_page: int = Query(20, ge=1, le=100),
    status: Optional[str] = None,
    _: None = Depends(require_permission("file.approve")),
):
    service = ApprovalService(db)
    files, total = await service.get_history(
        division_id=current_user.division_id, page=page, per_page=per_page, status=status
    )
    items = [
        {"id": f.id, "name": f.name, "status": f.status,
         "uploaded_by": f.uploaded_by,
         "uploader_name": f.uploader.full_name if f.uploader else None,
         "approved_by": f.approved_by,
         "approver_name": f.approver.full_name if f.approver else None,
         "approved_at": f.approved_at.isoformat() if f.approved_at else None,
         "rejection_reason": f.rejection_reason,
         "created_at": f.created_at.isoformat() if f.created_at else None}
        for f in files
    ]
    total_pages = (total + per_page - 1) // per_page
    return PaginatedResponse(
        data=items,
        meta=PaginationMeta(page=page, per_page=per_page, total=total,
                            total_pages=total_pages,
                            request_id=getattr(request.state, "request_id", None)),
    )
