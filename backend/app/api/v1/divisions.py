"""DMS Backend API - Division Endpoints."""



from fastapi import APIRouter, Depends, Request

from app.api.deps import CurrentUser, DbSession, get_client_ip, get_user_agent, require_permission
from app.schemas.common import Meta, SingleResponse
from app.schemas.division import DivisionCreate, DivisionResponse, DivisionUpdate
from app.services.division_service import DivisionService

router = APIRouter(prefix="/divisions", tags=["divisions"])


@router.get("", summary="List divisions")
async def list_divisions(request: Request, current_user: CurrentUser, db: DbSession):
    service = DivisionService(db)
    is_superadmin = current_user.role.is_superadmin if current_user.role else False
    divisions = await service.list_divisions(
        user_division_id=current_user.division_id, is_superadmin=is_superadmin
    )
    return {"data": divisions, "meta": {"request_id": getattr(request.state, "request_id", None)}}


@router.post("", status_code=201, summary="Create division")
async def create_division(
    request: Request, body: DivisionCreate, current_user: CurrentUser,
    db: DbSession, _: None = Depends(require_permission("division.create")),
):
    service = DivisionService(db)
    division = await service.create_division(
        name=body.name, description=body.description,
        created_by_id=current_user.id, ip_address=get_client_ip(request),
        user_agent=get_user_agent(request),
    )
    data = await service.get_division(division.id)
    return {"data": data, "meta": {"request_id": getattr(request.state, "request_id", None)}}


@router.get("/{division_id}", summary="Division detail")
async def get_division(request: Request, division_id: int, current_user: CurrentUser, db: DbSession):
    service = DivisionService(db)
    data = await service.get_division(division_id)
    return {"data": data, "meta": {"request_id": getattr(request.state, "request_id", None)}}


@router.put("/{division_id}", summary="Update division")
async def update_division(
    request: Request, division_id: int, body: DivisionUpdate,
    current_user: CurrentUser, db: DbSession,
    _: None = Depends(require_permission("division.edit")),
):
    service = DivisionService(db)
    await service.update_division(
        division_id=division_id, name=body.name, description=body.description,
        updated_by_id=current_user.id, ip_address=get_client_ip(request),
        user_agent=get_user_agent(request),
    )
    data = await service.get_division(division_id)
    return {"data": data, "meta": {"request_id": getattr(request.state, "request_id", None)}}


@router.delete("/{division_id}", summary="Delete division")
async def delete_division(
    request: Request, division_id: int, current_user: CurrentUser,
    db: DbSession, _: None = Depends(require_permission("division.delete")),
):
    service = DivisionService(db)
    await service.delete_division(
        division_id=division_id, deleted_by_id=current_user.id,
        ip_address=get_client_ip(request), user_agent=get_user_agent(request),
    )
    return {"data": None, "meta": {"request_id": getattr(request.state, "request_id", None), "message": "Division deleted"}}
