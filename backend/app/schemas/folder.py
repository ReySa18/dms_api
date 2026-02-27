"""DMS Backend API - Folder Pydantic Schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class FolderCreate(BaseModel):
    """Create folder request."""
    name: str = Field(..., min_length=1, max_length=200)
    description: Optional[str] = Field(None, max_length=1000)
    parent_folder_id: Optional[int] = Field(None, description="Parent folder ID (null for root)")


class FolderUpdate(BaseModel):
    """Update/rename/move folder request."""
    name: Optional[str] = Field(None, min_length=1, max_length=200)
    description: Optional[str] = Field(None, max_length=1000)
    parent_folder_id: Optional[int] = Field(None, description="Move to a different parent folder")


class FolderResponse(BaseModel):
    """Folder response schema."""
    id: int
    name: str
    description: Optional[str] = None
    division_id: int
    parent_folder_id: Optional[int] = None
    path: str
    created_by: int
    file_count: int = 0
    subfolder_count: int = 0
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class FolderTreeNode(BaseModel):
    """Recursive folder tree node."""
    id: int
    name: str
    path: str
    children: List["FolderTreeNode"] = []
    file_count: int = 0


class FolderContentsResponse(BaseModel):
    """Direct children of a folder."""
    folder: FolderResponse
    subfolders: List[FolderResponse] = []
    files: List[Dict[str, Any]] = []  # Will use FileResponse when available
