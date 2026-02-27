"""DMS Backend API - Role & Permission Pydantic Schemas."""

from __future__ import annotations

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field


class PermissionResponse(BaseModel):
    """Permission response schema."""
    id: int
    module: str
    action: str
    description: Optional[str] = None

    model_config = {"from_attributes": True}


class PermissionGroupResponse(BaseModel):
    """Permissions grouped by module."""
    module: str
    permissions: List[PermissionResponse]


class RoleCreate(BaseModel):
    """Create role request."""
    name: str = Field(..., min_length=1, max_length=100)
    description: Optional[str] = Field(None, max_length=500)
    is_superadmin: bool = False
    permission_ids: List[int] = Field(default_factory=list)


class RoleUpdate(BaseModel):
    """Update role request."""
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    description: Optional[str] = Field(None, max_length=500)
    permission_ids: Optional[List[int]] = None


class RoleResponse(BaseModel):
    """Role response schema."""
    id: int
    name: str
    description: Optional[str] = None
    is_superadmin: bool
    permissions: List[PermissionResponse] = []
    user_count: int = 0
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class RoleListResponse(BaseModel):
    """Simplified role for list endpoints."""
    id: int
    name: str
    description: Optional[str] = None
    is_superadmin: bool
    user_count: int = 0
    created_at: datetime

    model_config = {"from_attributes": True}
