"""DMS Backend API - File & Approval Pydantic Schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class FileUploadResponse(BaseModel):
    """Response after successful file upload."""
    id: int
    name: str
    original_filename: str
    file_type: str
    file_size: int
    folder_id: int
    division_id: int
    status: str
    checksum: str
    uploaded_by: int
    created_at: datetime

    model_config = {"from_attributes": True}


class FileResponse(BaseModel):
    """File detail response (no file_path exposed)."""
    id: int
    name: str
    original_filename: str
    file_type: str
    file_size: int
    folder_id: int
    division_id: int
    uploaded_by: int
    uploader_name: Optional[str] = None
    status: str
    approved_by: Optional[int] = None
    approver_name: Optional[str] = None
    approved_at: Optional[datetime] = None
    rejection_reason: Optional[str] = None
    checksum: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class FileUpdate(BaseModel):
    """Update file display name or move to different folder."""
    name: Optional[str] = Field(None, min_length=1, max_length=300)
    folder_id: Optional[int] = None


class FileListResponse(BaseModel):
    """Simplified file for list endpoints."""
    id: int
    name: str
    file_type: str
    file_size: int
    status: str
    folder_id: int
    uploaded_by: int
    uploader_name: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class FilePreviewResponse(BaseModel):
    """Extracted text content of a file."""
    id: int
    name: str
    file_type: str
    content: str


# ── Approval Schemas ────────────────────────────────


class ApprovalRequest(BaseModel):
    """Approve file request (no body needed)."""
    pass


class RejectionRequest(BaseModel):
    """Reject file request with mandatory reason."""
    reason: str = Field(
        ...,
        min_length=10,
        max_length=2000,
        description="Reason for rejection (minimum 10 characters)",
    )


class ApprovalResponse(BaseModel):
    """Response after approval/rejection action."""
    id: int
    name: str
    status: str
    approved_by: Optional[int] = None
    approved_at: Optional[datetime] = None
    rejection_reason: Optional[str] = None

    model_config = {"from_attributes": True}


class ApprovalHistoryResponse(BaseModel):
    """Approval history entry."""
    id: int
    name: str
    status: str
    uploaded_by: int
    uploader_name: Optional[str] = None
    approved_by: Optional[int] = None
    approver_name: Optional[str] = None
    approved_at: Optional[datetime] = None
    rejection_reason: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}
