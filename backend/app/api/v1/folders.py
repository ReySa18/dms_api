"""DMS Backend API - Folder Endpoints."""



from typing import Optional

from fastapi import APIRouter, Depends, Query, Request

from app.api.deps import CurrentUser, DbSession, get_client_ip, get_user_agent, require_permission
from app.schemas.common import Meta, SingleResponse
from app.schemas.folder import FolderCreate, FolderResponse, FolderUpdate
from app.services.folder_service import FolderService

router = APIRouter(prefix="/folders", tags=["folders"])


@router.get("", summary="List folders in user's division")
async def list_folders(
    request: Request, current_user: CurrentUser, db: DbSession,
    parent_folder_id: Optional[int] = Query(None),
    _: None = Depends(require_permission("folder.browse")),
):
    service = FolderService(db)
    folders = await service.list_folders(current_user.division_id, parent_folder_id)
    data = [
        FolderResponse(
            id=f.id, name=f.name, description=f.description,
            division_id=f.division_id, parent_folder_id=f.parent_folder_id,
            path=f.path, created_by=f.created_by,
            created_at=f.created_at, updated_at=f.updated_at,
        ) for f in folders
    ]
    return {"data": data, "meta": {"request_id": getattr(request.state, "request_id", None)}}


@router.post("", status_code=201, summary="Create folder")
async def create_folder(
    request: Request, body: FolderCreate, current_user: CurrentUser,
    db: DbSession, _: None = Depends(require_permission("folder.create")),
):
    service = FolderService(db)
    folder = await service.create_folder(
        name=body.name, division_id=current_user.division_id,
        created_by=current_user.id, description=body.description,
        parent_folder_id=body.parent_folder_id,
        ip_address=get_client_ip(request), user_agent=get_user_agent(request),
    )
    resp = FolderResponse(
        id=folder.id, name=folder.name, description=folder.description,
        division_id=folder.division_id, parent_folder_id=folder.parent_folder_id,
        path=folder.path, created_by=folder.created_by,
        created_at=folder.created_at, updated_at=folder.updated_at,
    )
    return SingleResponse(data=resp, meta=Meta(request_id=getattr(request.state, "request_id", None)))


@router.get("/{folder_id}", summary="Folder metadata")
async def get_folder(
    request: Request, folder_id: int, current_user: CurrentUser, db: DbSession,
    _: None = Depends(require_permission("folder.browse")),
):
    service = FolderService(db)
    folder = await service.get_folder(folder_id, current_user.division_id)
    resp = FolderResponse(
        id=folder.id, name=folder.name, description=folder.description,
        division_id=folder.division_id, parent_folder_id=folder.parent_folder_id,
        path=folder.path, created_by=folder.created_by,
        created_at=folder.created_at, updated_at=folder.updated_at,
    )
    return SingleResponse(data=resp, meta=Meta(request_id=getattr(request.state, "request_id", None)))


@router.put("/{folder_id}", summary="Rename or move folder")
async def update_folder(
    request: Request, folder_id: int, body: FolderUpdate,
    current_user: CurrentUser, db: DbSession,
    _: None = Depends(require_permission("folder.edit")),
):
    service = FolderService(db)
    folder = await service.update_folder(
        folder_id=folder_id, division_id=current_user.division_id,
        updated_by=current_user.id, name=body.name,
        description=body.description, parent_folder_id=body.parent_folder_id,
        ip_address=get_client_ip(request), user_agent=get_user_agent(request),
    )
    resp = FolderResponse(
        id=folder.id, name=folder.name, description=folder.description,
        division_id=folder.division_id, parent_folder_id=folder.parent_folder_id,
        path=folder.path, created_by=folder.created_by,
        created_at=folder.created_at, updated_at=folder.updated_at,
    )
    return SingleResponse(data=resp, meta=Meta(request_id=getattr(request.state, "request_id", None)))


@router.delete("/{folder_id}", summary="Delete folder (cascading)")
async def delete_folder(
    request: Request, folder_id: int, current_user: CurrentUser,
    db: DbSession, _: None = Depends(require_permission("folder.delete")),
):
    service = FolderService(db)
    await service.delete_folder(
        folder_id=folder_id, division_id=current_user.division_id,
        deleted_by=current_user.id, ip_address=get_client_ip(request),
        user_agent=get_user_agent(request),
    )
    return {"data": None, "meta": {"request_id": getattr(request.state, "request_id", None), "message": "Folder and contents deleted"}}


@router.get("/{folder_id}/tree", summary="Full subtree as nested JSON")
async def folder_tree(
    request: Request, folder_id: int, current_user: CurrentUser,
    db: DbSession, _: None = Depends(require_permission("folder.browse")),
):
    service = FolderService(db)
    tree = await service.get_tree(folder_id, current_user.division_id)
    return {"data": tree, "meta": {"request_id": getattr(request.state, "request_id", None)}}


@router.get("/{folder_id}/contents", summary="Direct children (subfolders + files)")
async def folder_contents(
    request: Request, folder_id: int, current_user: CurrentUser,
    db: DbSession, _: None = Depends(require_permission("folder.browse")),
):
    service = FolderService(db)
    contents = await service.get_contents(folder_id, current_user.division_id)
    return {"data": contents, "meta": {"request_id": getattr(request.state, "request_id", None)}}
