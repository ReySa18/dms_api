"""DMS Backend API - Division Pydantic Schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class DivisionCreate(BaseModel):
    """Create division request."""
    name: str = Field(..., min_length=1, max_length=200)
    description: Optional[str] = Field(None, max_length=1000)


class DivisionUpdate(BaseModel):
    """Update division request."""
    name: Optional[str] = Field(None, min_length=1, max_length=200)
    description: Optional[str] = Field(None, max_length=1000)


class DivisionResponse(BaseModel):
    """Division response schema."""
    id: int
    name: str
    description: Optional[str] = None
    created_by: Optional[int] = None
    folder_count: int = 0
    file_count: int = 0
    user_count: int = 0
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class DivisionListResponse(BaseModel):
    """Simplified division for list endpoints."""
    id: int
    name: str
    description: Optional[str] = None
    folder_count: int = 0
    file_count: int = 0
    created_at: datetime

    model_config = {"from_attributes": True}
