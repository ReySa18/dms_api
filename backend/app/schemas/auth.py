"""DMS Backend API - Auth Pydantic Schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    """Login request body."""
    username: str = Field(..., min_length=1, description="Username or email")
    password: str = Field(..., min_length=1, description="User password")

    model_config = {
        "json_schema_extra": {
            "examples": [
                {"username": "admin", "password": "Admin@123!"}
            ]
        }
    }


class TokenPair(BaseModel):
    """Access + refresh token pair returned on login/refresh."""
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int = Field(..., description="Access token TTL in seconds")


class RefreshRequest(BaseModel):
    """Refresh token request body."""
    refresh_token: str = Field(..., min_length=1, description="Refresh token string")


class PasswordChangeRequest(BaseModel):
    """Change password request."""
    current_password: str = Field(..., min_length=1, description="Current password")
    new_password: str = Field(
        ...,
        min_length=8,
        max_length=128,
        description="New password (min 8 characters)",
    )


class UserProfile(BaseModel):
    """Current user profile returned by GET /auth/me."""
    id: int
    username: str
    email: str
    full_name: str
    role_id: int
    role_name: Optional[str] = None
    division_id: Optional[int] = None
    division_name: Optional[str] = None
    is_active: bool
    is_superadmin: bool = False
    last_login_at: Optional[datetime] = None
    created_at: datetime

    model_config = {"from_attributes": True}
