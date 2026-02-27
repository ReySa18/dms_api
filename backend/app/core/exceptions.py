"""DMS Backend API - Custom Exceptions & Global Error Handlers."""

from __future__ import annotations

from typing import Any, Dict, Optional

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

import structlog

logger = structlog.get_logger()


# ── Custom Exception Classes ────────────────────────


class DmsException(Exception):
    """Base exception for all DMS errors."""

    def __init__(
        self,
        code: str,
        message: str,
        status_code: int = 500,
        detail: Optional[Any] = None,
    ):
        self.code = code
        self.message = message
        self.status_code = status_code
        self.detail = detail
        super().__init__(message)


class NotFoundException(DmsException):
    def __init__(self, message: str = "Resource not found", detail: Optional[Any] = None):
        super().__init__(code="NOT_FOUND", message=message, status_code=404, detail=detail)


class ForbiddenException(DmsException):
    def __init__(self, message: str = "Insufficient permissions", detail: Optional[Any] = None):
        super().__init__(code="FORBIDDEN", message=message, status_code=403, detail=detail)


class UnauthorizedException(DmsException):
    def __init__(self, message: str = "Authentication required", detail: Optional[Any] = None):
        super().__init__(code="UNAUTHORIZED", message=message, status_code=401, detail=detail)


class ConflictException(DmsException):
    def __init__(self, message: str = "Resource conflict", detail: Optional[Any] = None):
        super().__init__(code="CONFLICT", message=message, status_code=409, detail=detail)


class AccountLockedException(DmsException):
    def __init__(self, retry_after: int, message: str = "Account is locked"):
        super().__init__(
            code="ACCOUNT_LOCKED",
            message=message,
            status_code=423,
            detail={"retry_after": retry_after},
        )


class FileTooLargeException(DmsException):
    def __init__(self, message: str = "File exceeds maximum allowed size"):
        super().__init__(code="FILE_TOO_LARGE", message=message, status_code=413)


class BadRequestException(DmsException):
    def __init__(self, message: str = "Bad request", detail: Optional[Any] = None):
        super().__init__(code="BAD_REQUEST", message=message, status_code=400, detail=detail)


# ── Error Response Builder ──────────────────────────


def _build_error_response(
    request: Request,
    status_code: int,
    code: str,
    message: str,
    detail: Optional[Any] = None,
) -> JSONResponse:
    """Build a consistent error response envelope."""
    request_id = getattr(request.state, "request_id", None)
    body: Dict[str, Any] = {
        "error": {
            "code": code,
            "message": message,
            "detail": detail,
        },
        "meta": {"request_id": request_id},
    }
    return JSONResponse(status_code=status_code, content=body)


# ── Global Exception Handlers ───────────────────────


def register_exception_handlers(app: FastAPI) -> None:
    """Register all global exception handlers on the FastAPI app."""

    @app.exception_handler(DmsException)
    async def dms_exception_handler(request: Request, exc: DmsException) -> JSONResponse:
        logger.warning(
            "dms_exception",
            code=exc.code,
            message=exc.message,
            status_code=exc.status_code,
        )
        return _build_error_response(
            request,
            status_code=exc.status_code,
            code=exc.code,
            message=exc.message,
            detail=exc.detail,
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        logger.warning("validation_error", errors=exc.errors())
        return _build_error_response(
            request,
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            code="VALIDATION_ERROR",
            message="Request validation failed",
            detail=exc.errors(),
        )

    @app.exception_handler(SQLAlchemyError)
    async def sqlalchemy_exception_handler(
        request: Request, exc: SQLAlchemyError
    ) -> JSONResponse:
        logger.error("database_error", error=str(exc), exc_info=True)
        from app.config import get_settings

        settings = get_settings()
        detail = str(exc) if not settings.is_production else None
        return _build_error_response(
            request,
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            code="DATABASE_ERROR",
            message="A database error occurred",
            detail=detail,
        )

    @app.exception_handler(OSError)
    async def os_exception_handler(request: Request, exc: OSError) -> JSONResponse:
        logger.error("filesystem_error", error=str(exc), exc_info=True)
        return _build_error_response(
            request,
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            code="FILESYSTEM_ERROR",
            message="A filesystem error occurred",
        )

    @app.exception_handler(Exception)
    async def general_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        logger.error("unhandled_exception", error=str(exc), exc_info=True)
        return _build_error_response(
            request,
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            code="INTERNAL_ERROR",
            message="An internal server error occurred",
        )
