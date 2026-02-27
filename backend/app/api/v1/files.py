"""DMS Backend API - File Endpoints."""


from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, Query, Request, UploadFile
from fastapi.responses import StreamingResponse

from app.api.deps import CurrentUser, DbSession, get_client_ip, get_user_agent, require_permission
from app.config import get_settings
from app.core.rate_limiter import limiter
from app.schemas.common import Meta, PaginatedResponse, PaginationMeta, SingleResponse
from app.schemas.file import FileListResponse, FilePreviewResponse, FileResponse, FileUpdate, FileUploadResponse
from app.services.file_service import FileService
from app.utils.document_parser import extract_text

settings = get_settings()
router = APIRouter(prefix="/files", tags=["files"])


@router.get("", summary="List files in division")
async def list_files(
    request: Request, current_user: CurrentUser, db: DbSession,
    page: int = Query(1, ge=1), per_page: int = Query(20, ge=1, le=100),
    folder_id: Optional[int] = None, status: Optional[str] = None,
    file_type: Optional[str] = None, search: Optional[str] = None,
    sort_by: str = "created_at", sort_order: str = "desc",
    _: None = Depends(require_permission("file.browse")),
):
    service = FileService(db)
    files, total = await service.list_files(
        division_id=current_user.division_id, page=page, per_page=per_page,
        folder_id=folder_id, status=status, file_type=file_type,
        search=search, sort_by=sort_by, sort_order=sort_order,
    )
    items = [
        FileListResponse(
            id=f.id, name=f.name, file_type=f.file_type, file_size=f.file_size,
            status=f.status, folder_id=f.folder_id, uploaded_by=f.uploaded_by,
            uploader_name=f.uploader.full_name if f.uploader else None,
            created_at=f.created_at,
        ) for f in files
    ]
    total_pages = (total + per_page - 1) // per_page
    return PaginatedResponse(
        data=items,
        meta=PaginationMeta(page=page, per_page=per_page, total=total,
                            total_pages=total_pages,
                            request_id=getattr(request.state, "request_id", None)),
    )


@router.post("/upload", status_code=201, summary="Upload file")
@limiter.limit("30/minute")
async def upload_file(
    request: Request, current_user: CurrentUser, db: DbSession,
    file: UploadFile = File(...),
    folder_id: int = Form(...),
    display_name: str = Form(""),
    _: None = Depends(require_permission("file.upload")),
):
    content = await file.read()
    service = FileService(db)
    result = await service.upload_file(
        file_content=content, original_filename=file.filename or "unnamed",
        display_name=display_name or file.filename or "unnamed",
        folder_id=folder_id, division_id=current_user.division_id,
        uploaded_by=current_user.id, uploader_name=current_user.full_name,
        ip_address=get_client_ip(request), user_agent=get_user_agent(request),
    )
    resp = FileUploadResponse(
        id=result.id, name=result.name, original_filename=result.original_filename,
        file_type=result.file_type, file_size=result.file_size,
        folder_id=result.folder_id, division_id=result.division_id,
        status=result.status, checksum=result.checksum,
        uploaded_by=result.uploaded_by, created_at=result.created_at,
    )
    return SingleResponse(data=resp, meta=Meta(request_id=getattr(request.state, "request_id", None)))


@router.get("/recent", summary="Last 20 files in division")
async def recent_files(request: Request, current_user: CurrentUser, db: DbSession):
    service = FileService(db)
    files = await service.get_recent_files(current_user.division_id)
    items = [
        FileListResponse(
            id=f.id, name=f.name, file_type=f.file_type, file_size=f.file_size,
            status=f.status, folder_id=f.folder_id, uploaded_by=f.uploaded_by,
            uploader_name=f.uploader.full_name if f.uploader else None,
            created_at=f.created_at,
        ) for f in files
    ]
    return {"data": items, "meta": {"request_id": getattr(request.state, "request_id", None)}}


@router.get("/search", summary="Search files by name")
async def search_files(
    request: Request, current_user: CurrentUser, db: DbSession,
    q: str = Query(..., min_length=1), page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
):
    service = FileService(db)
    files, total = await service.search_files(
        current_user.division_id, q, page, per_page
    )
    items = [
        FileListResponse(
            id=f.id, name=f.name, file_type=f.file_type, file_size=f.file_size,
            status=f.status, folder_id=f.folder_id, uploaded_by=f.uploaded_by,
            created_at=f.created_at,
        ) for f in files
    ]
    total_pages = (total + per_page - 1) // per_page
    return PaginatedResponse(
        data=items,
        meta=PaginationMeta(page=page, per_page=per_page, total=total,
                            total_pages=total_pages,
                            request_id=getattr(request.state, "request_id", None)),
    )


@router.get("/my-uploads", summary="Current user's uploads")
async def my_uploads(
    request: Request, current_user: CurrentUser, db: DbSession,
    page: int = Query(1, ge=1), per_page: int = Query(20, ge=1, le=100),
):
    service = FileService(db)
    files, total = await service.get_user_files(current_user.id, page, per_page)
    items = [
        FileListResponse(
            id=f.id, name=f.name, file_type=f.file_type, file_size=f.file_size,
            status=f.status, folder_id=f.folder_id, uploaded_by=f.uploaded_by,
            created_at=f.created_at,
        ) for f in files
    ]
    total_pages = (total + per_page - 1) // per_page
    return PaginatedResponse(
        data=items,
        meta=PaginationMeta(page=page, per_page=per_page, total=total,
                            total_pages=total_pages,
                            request_id=getattr(request.state, "request_id", None)),
    )


@router.get("/{file_id}", summary="File metadata")
async def get_file(
    request: Request, file_id: int, current_user: CurrentUser, db: DbSession,
):
    service = FileService(db)
    file = await service.get_file(file_id, current_user.division_id)
    resp = FileResponse(
        id=file.id, name=file.name, original_filename=file.original_filename,
        file_type=file.file_type, file_size=file.file_size,
        folder_id=file.folder_id, division_id=file.division_id,
        uploaded_by=file.uploaded_by,
        uploader_name=file.uploader.full_name if file.uploader else None,
        status=file.status, approved_by=file.approved_by,
        approver_name=file.approver.full_name if file.approver else None,
        approved_at=file.approved_at, rejection_reason=file.rejection_reason,
        checksum=file.checksum, created_at=file.created_at, updated_at=file.updated_at,
    )
    return SingleResponse(data=resp, meta=Meta(request_id=getattr(request.state, "request_id", None)))


@router.put("/{file_id}", summary="Update file name or move")
async def update_file(
    request: Request, file_id: int, body: FileUpdate,
    current_user: CurrentUser, db: DbSession,
    _: None = Depends(require_permission("file.edit")),
):
    service = FileService(db)
    file = await service.update_file(
        file_id=file_id, division_id=current_user.division_id,
        updated_by=current_user.id, name=body.name, folder_id=body.folder_id,
        ip_address=get_client_ip(request),
    )
    resp = FileResponse(
        id=file.id, name=file.name, original_filename=file.original_filename,
        file_type=file.file_type, file_size=file.file_size,
        folder_id=file.folder_id, division_id=file.division_id,
        uploaded_by=file.uploaded_by, status=file.status,
        checksum=file.checksum, created_at=file.created_at, updated_at=file.updated_at,
    )
    return SingleResponse(data=resp, meta=Meta(request_id=getattr(request.state, "request_id", None)))


@router.delete("/{file_id}", summary="Delete file")
async def delete_file(
    request: Request, file_id: int, current_user: CurrentUser,
    db: DbSession, _: None = Depends(require_permission("file.delete")),
):
    service = FileService(db)
    await service.delete_file(
        file_id=file_id, division_id=current_user.division_id,
        deleted_by=current_user.id, ip_address=get_client_ip(request),
    )
    return {"data": None, "meta": {"request_id": getattr(request.state, "request_id", None)}}


@router.get("/{file_id}/download", summary="Download file")
async def download_file(
    request: Request, file_id: int, current_user: CurrentUser, db: DbSession,
):
    service = FileService(db)
    file = await service.get_file(file_id, current_user.division_id)
    file_path = await service.get_file_path(file_id, current_user.division_id)

    def iterfile():
        with open(file_path, "rb") as f:
            while chunk := f.read(8192):
                yield chunk

    return StreamingResponse(
        iterfile(),
        media_type="application/octet-stream",
        headers={"Content-Disposition": f'attachment; filename="{file.original_filename}"'},
    )


@router.get("/{file_id}/preview", summary="Preview extracted text")
async def preview_file(
    request: Request, file_id: int, current_user: CurrentUser, db: DbSession,
):
    service = FileService(db)
    file = await service.get_file(file_id, current_user.division_id)
    file_path = await service.get_file_path(file_id, current_user.division_id)
    content = file_path.read_bytes()
    text = extract_text(content, file.file_type)
    resp = FilePreviewResponse(id=file.id, name=file.name, file_type=file.file_type, content=text)
    return SingleResponse(data=resp, meta=Meta(request_id=getattr(request.state, "request_id", None)))
