"""DMS Backend API - User Management Endpoints (Superadmin only)."""



from typing import Optional

from fastapi import APIRouter, Depends, Query, Request

from app.api.deps import CurrentUser, DbSession, get_client_ip, get_user_agent, require_permission
from app.schemas.common import Meta, PaginatedResponse, PaginationMeta, SingleResponse
from app.schemas.user import UserCreate, UserListResponse, UserResponse, UserUpdate
from app.services.user_service import UserService

router = APIRouter(prefix="/users", tags=["users"])


@router.get("", response_model=PaginatedResponse[UserListResponse], summary="List users")
async def list_users(
    request: Request,
    current_user: CurrentUser,
    db: DbSession,
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    division_id: Optional[int] = None,
    role_id: Optional[int] = None,
    is_active: Optional[bool] = None,
    search: Optional[str] = None,
    sort_by: str = "created_at",
    sort_order: str = "desc",
    _: None = Depends(require_permission("user.browse")),
):
    service = UserService(db)
    users, total = await service.list_users(
        page=page, per_page=per_page, division_id=division_id,
        role_id=role_id, is_active=is_active, search=search,
        sort_by=sort_by, sort_order=sort_order,
    )
    items = [
        UserListResponse(
            id=u.id, username=u.username, email=u.email,
            full_name=u.full_name,
            role_name=u.role.name if u.role else None,
            division_name=u.division.name if u.division else None,
            is_active=u.is_active, created_at=u.created_at,
        ) for u in users
    ]
    total_pages = (total + per_page - 1) // per_page
    return PaginatedResponse(
        data=items,
        meta=PaginationMeta(
            page=page, per_page=per_page, total=total,
            total_pages=total_pages,
            request_id=getattr(request.state, "request_id", None),
        ),
    )


@router.post("", response_model=SingleResponse[UserResponse], status_code=201, summary="Create user")
async def create_user(
    request: Request, body: UserCreate, current_user: CurrentUser,
    db: DbSession, _: None = Depends(require_permission("user.create")),
):
    service = UserService(db)
    user = await service.create_user(
        username=body.username, email=body.email, password=body.password,
        full_name=body.full_name, role_id=body.role_id,
        division_id=body.division_id, is_active=body.is_active,
        created_by_id=current_user.id, ip_address=get_client_ip(request),
        user_agent=get_user_agent(request),
    )
    resp = UserResponse(
        id=user.id, username=user.username, email=user.email,
        full_name=user.full_name, role_id=user.role_id,
        role_name=user.role.name if user.role else None,
        division_id=user.division_id,
        division_name=user.division.name if user.division else None,
        is_active=user.is_active, last_login_at=user.last_login_at,
        created_at=user.created_at, updated_at=user.updated_at,
    )
    return SingleResponse(data=resp, meta=Meta(request_id=getattr(request.state, "request_id", None)))


@router.get("/{user_id}", response_model=SingleResponse[UserResponse], summary="Get user detail")
async def get_user(
    request: Request, user_id: int, db: DbSession,
    _: None = Depends(require_permission("user.browse")),
):
    service = UserService(db)
    user = await service.get_user(user_id)
    resp = UserResponse(
        id=user.id, username=user.username, email=user.email,
        full_name=user.full_name, role_id=user.role_id,
        role_name=user.role.name if user.role else None,
        division_id=user.division_id,
        division_name=user.division.name if user.division else None,
        is_active=user.is_active, last_login_at=user.last_login_at,
        created_at=user.created_at, updated_at=user.updated_at,
    )
    return SingleResponse(data=resp, meta=Meta(request_id=getattr(request.state, "request_id", None)))


@router.put("/{user_id}", response_model=SingleResponse[UserResponse], summary="Update user")
async def update_user(
    request: Request, user_id: int, body: UserUpdate,
    current_user: CurrentUser, db: DbSession,
    _: None = Depends(require_permission("user.edit")),
):
    service = UserService(db)
    user = await service.update_user(
        user_id=user_id, full_name=body.full_name, role_id=body.role_id,
        division_id=body.division_id, is_active=body.is_active,
        updated_by_id=current_user.id, ip_address=get_client_ip(request),
        user_agent=get_user_agent(request),
    )
    resp = UserResponse(
        id=user.id, username=user.username, email=user.email,
        full_name=user.full_name, role_id=user.role_id,
        role_name=user.role.name if user.role else None,
        division_id=user.division_id,
        division_name=user.division.name if user.division else None,
        is_active=user.is_active, last_login_at=user.last_login_at,
        created_at=user.created_at, updated_at=user.updated_at,
    )
    return SingleResponse(data=resp, meta=Meta(request_id=getattr(request.state, "request_id", None)))


@router.delete("/{user_id}", response_model=SingleResponse[UserResponse], summary="Soft-delete user")
async def delete_user(
    request: Request, user_id: int, current_user: CurrentUser,
    db: DbSession, _: None = Depends(require_permission("user.delete")),
):
    service = UserService(db)
    user = await service.delete_user(
        user_id=user_id, deleted_by_id=current_user.id,
        ip_address=get_client_ip(request), user_agent=get_user_agent(request),
    )
    resp = UserResponse(
        id=user.id, username=user.username, email=user.email,
        full_name=user.full_name, role_id=user.role_id,
        is_active=user.is_active, last_login_at=user.last_login_at,
        created_at=user.created_at, updated_at=user.updated_at,
    )
    return SingleResponse(data=resp, meta=Meta(request_id=getattr(request.state, "request_id", None)))
