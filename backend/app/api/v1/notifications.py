"""DMS Backend API - Notification Endpoints."""



from typing import Optional

from fastapi import APIRouter, Depends, Query, Request

from app.api.deps import CurrentUser, DbSession
from app.schemas.common import Meta, MessageResponse, PaginatedResponse, PaginationMeta, SingleResponse
from app.services.notification_service import NotificationService

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get("", summary="List notifications")
async def list_notifications(
    request: Request, current_user: CurrentUser, db: DbSession,
    page: int = Query(1, ge=1), per_page: int = Query(20, ge=1, le=100),
    is_read: Optional[bool] = None,
):
    service = NotificationService(db)
    notifs, total = await service.list_notifications(
        current_user.id, page, per_page, is_read
    )
    items = [
        {"id": n.id, "type": n.type, "title": n.title, "message": n.message,
         "related_entity_type": n.related_entity_type, "related_entity_id": n.related_entity_id,
         "is_read": n.is_read, "created_at": n.created_at.isoformat() if n.created_at else None}
        for n in notifs
    ]
    total_pages = (total + per_page - 1) // per_page
    return PaginatedResponse(
        data=items,
        meta=PaginationMeta(page=page, per_page=per_page, total=total, total_pages=total_pages,
                            request_id=getattr(request.state, "request_id", None)),
    )


@router.get("/count", summary="Unread notification count")
async def unread_count(request: Request, current_user: CurrentUser, db: DbSession):
    service = NotificationService(db)
    count = await service.get_unread_count(current_user.id)
    return {"data": {"unread_count": count}, "meta": {"request_id": getattr(request.state, "request_id", None)}}


@router.put("/{notification_id}/read", summary="Mark as read")
async def mark_read(request: Request, notification_id: int, current_user: CurrentUser, db: DbSession):
    service = NotificationService(db)
    await service.mark_as_read(notification_id, current_user.id)
    return MessageResponse(message="Notification marked as read", meta=Meta(request_id=getattr(request.state, "request_id", None)))


@router.put("/read-all", summary="Mark all as read")
async def mark_all_read(request: Request, current_user: CurrentUser, db: DbSession):
    service = NotificationService(db)
    count = await service.mark_all_as_read(current_user.id)
    return {"data": {"marked_count": count}, "meta": {"request_id": getattr(request.state, "request_id", None)}}


@router.delete("/{notification_id}", summary="Delete notification")
async def delete_notification(request: Request, notification_id: int, current_user: CurrentUser, db: DbSession):
    service = NotificationService(db)
    await service.delete_notification(notification_id, current_user.id)
    return MessageResponse(message="Notification deleted", meta=Meta(request_id=getattr(request.state, "request_id", None)))


@router.delete("/clear-all", summary="Delete all notifications")
async def clear_all(request: Request, current_user: CurrentUser, db: DbSession):
    service = NotificationService(db)
    count = await service.clear_all(current_user.id)
    return {"data": {"deleted_count": count}, "meta": {"request_id": getattr(request.state, "request_id", None)}}
