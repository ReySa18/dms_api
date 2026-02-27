"""DMS Backend API - Roles & Permissions Endpoints."""



from collections import defaultdict
from typing import List

from fastapi import APIRouter, Depends, Request

from app.api.deps import CurrentUser, DbSession, get_client_ip, get_user_agent, require_permission
from app.schemas.common import Meta, SingleResponse
from app.schemas.role import (
    PermissionGroupResponse, PermissionResponse, RoleCreate,
    RoleListResponse, RoleResponse, RoleUpdate,
)
from app.services.role_service import RoleService

router = APIRouter(prefix="/roles", tags=["roles"])


@router.get("", summary="List roles with user counts")
async def list_roles(
    request: Request, db: DbSession,
    _: None = Depends(require_permission("role.browse")),
):
    service = RoleService(db)
    roles = await service.list_roles()
    return {"data": roles, "meta": {"request_id": getattr(request.state, "request_id", None)}}


@router.post("", response_model=SingleResponse[RoleResponse], status_code=201, summary="Create role")
async def create_role(
    request: Request, body: RoleCreate, current_user: CurrentUser,
    db: DbSession, _: None = Depends(require_permission("role.create")),
):
    service = RoleService(db)
    role = await service.create_role(
        name=body.name, description=body.description,
        is_superadmin=body.is_superadmin, permission_ids=body.permission_ids,
        created_by_id=current_user.id, ip_address=get_client_ip(request),
        user_agent=get_user_agent(request),
    )
    perms = [PermissionResponse(id=p.id, module=p.module, action=p.action, description=p.description)
             for p in role.permissions]
    resp = RoleResponse(
        id=role.id, name=role.name, description=role.description,
        is_superadmin=role.is_superadmin, permissions=perms,
        created_at=role.created_at, updated_at=role.updated_at,
    )
    return SingleResponse(data=resp, meta=Meta(request_id=getattr(request.state, "request_id", None)))


@router.get("/{role_id}", response_model=SingleResponse[RoleResponse], summary="Get role detail")
async def get_role(
    request: Request, role_id: int, db: DbSession,
    _: None = Depends(require_permission("role.browse")),
):
    service = RoleService(db)
    role = await service.get_role(role_id)
    perms = [PermissionResponse(id=p.id, module=p.module, action=p.action, description=p.description)
             for p in role.permissions]
    resp = RoleResponse(
        id=role.id, name=role.name, description=role.description,
        is_superadmin=role.is_superadmin, permissions=perms,
        created_at=role.created_at, updated_at=role.updated_at,
    )
    return SingleResponse(data=resp, meta=Meta(request_id=getattr(request.state, "request_id", None)))


@router.put("/{role_id}", response_model=SingleResponse[RoleResponse], summary="Update role")
async def update_role(
    request: Request, role_id: int, body: RoleUpdate,
    current_user: CurrentUser, db: DbSession,
    _: None = Depends(require_permission("role.edit")),
):
    service = RoleService(db)
    role = await service.update_role(
        role_id=role_id, name=body.name, description=body.description,
        permission_ids=body.permission_ids,
        updated_by_id=current_user.id, ip_address=get_client_ip(request),
        user_agent=get_user_agent(request),
    )
    perms = [PermissionResponse(id=p.id, module=p.module, action=p.action, description=p.description)
             for p in role.permissions]
    resp = RoleResponse(
        id=role.id, name=role.name, description=role.description,
        is_superadmin=role.is_superadmin, permissions=perms,
        created_at=role.created_at, updated_at=role.updated_at,
    )
    return SingleResponse(data=resp, meta=Meta(request_id=getattr(request.state, "request_id", None)))


@router.delete("/{role_id}", summary="Delete role")
async def delete_role(
    request: Request, role_id: int, current_user: CurrentUser,
    db: DbSession, _: None = Depends(require_permission("role.delete")),
):
    service = RoleService(db)
    await service.delete_role(
        role_id=role_id, deleted_by_id=current_user.id,
        ip_address=get_client_ip(request), user_agent=get_user_agent(request),
    )
    return {"data": None, "meta": {"request_id": getattr(request.state, "request_id", None), "message": "Role deleted"}}


# Permissions endpoint (under /roles prefix for grouping)
@router.get("/permissions/list", summary="List all permissions grouped by module")
async def list_permissions(
    request: Request, db: DbSession,
    _: None = Depends(require_permission("role.browse")),
):
    service = RoleService(db)
    permissions = await service.list_permissions()
    grouped = defaultdict(list)
    for p in permissions:
        grouped[p.module].append(
            PermissionResponse(id=p.id, module=p.module, action=p.action, description=p.description)
        )
    result = [PermissionGroupResponse(module=m, permissions=ps) for m, ps in grouped.items()]
    return {"data": result, "meta": {"request_id": getattr(request.state, "request_id", None)}}
