"""DMS Backend API - User Pydantic Schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, EmailStr, Field


class UserCreate(BaseModel):
    """Create user request."""
    username: str = Field(..., min_length=3, max_length=100)
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)
    full_name: str = Field(..., min_length=1, max_length=200)
    role_id: int
    division_id: Optional[int] = None
    is_active: bool = True


class UserUpdate(BaseModel):
    """Update user request."""
    full_name: Optional[str] = Field(None, min_length=1, max_length=200)
    role_id: Optional[int] = None
    division_id: Optional[int] = None
    is_active: Optional[bool] = None


class UserResponse(BaseModel):
    """User response schema."""
    id: int
    username: str
    email: str
    full_name: str
    role_id: int
    role_name: Optional[str] = None
    division_id: Optional[int] = None
    division_name: Optional[str] = None
    is_active: bool
    last_login_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class UserListResponse(BaseModel):
    """Simplified user for list endpoints."""
    id: int
    username: str
    email: str
    full_name: str
    role_name: Optional[str] = None
    division_name: Optional[str] = None
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}
