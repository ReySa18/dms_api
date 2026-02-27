"""DMS Backend API - Common Pydantic Schemas (Response Envelope, Pagination, Errors)."""

from __future__ import annotations

from typing import Any, Generic, List, Optional, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


class Meta(BaseModel):
    """Response metadata."""
    request_id: Optional[str] = None


class PaginationMeta(Meta):
    """Pagination metadata for list responses."""
    page: int = 1
    per_page: int = 20
    total: int = 0
    total_pages: int = 0


class SingleResponse(BaseModel, Generic[T]):
    """Standard response envelope for a single item."""
    data: T
    meta: Meta = Field(default_factory=Meta)


class PaginatedResponse(BaseModel, Generic[T]):
    """Standard response envelope for a paginated list."""
    data: List[T]
    meta: PaginationMeta = Field(default_factory=PaginationMeta)


class ErrorDetail(BaseModel):
    """Error detail structure."""
    code: str
    message: str
    detail: Optional[Any] = None


class ErrorResponse(BaseModel):
    """Standard error response envelope."""
    error: ErrorDetail
    meta: Meta = Field(default_factory=Meta)


class MessageResponse(BaseModel):
    """Simple message response."""
    message: str
    meta: Meta = Field(default_factory=Meta)


class PaginationParams(BaseModel):
    """Common pagination query parameters."""
    page: int = Field(default=1, ge=1, description="Page number")
    per_page: int = Field(default=20, ge=1, le=100, description="Items per page")
    sort_by: Optional[str] = Field(default=None, description="Field to sort by")
    sort_order: str = Field(default="desc", pattern="^(asc|desc)$", description="Sort order")
