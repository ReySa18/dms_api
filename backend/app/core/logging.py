"""DMS Backend API - Structured Logging & Request ID Middleware."""

from __future__ import annotations

import uuid
from typing import Callable

import structlog
from fastapi import FastAPI, Request, Response
from starlette.middleware.base import BaseHTTPMiddleware

from app.config import get_settings


def configure_logging() -> None:
    """Configure structlog for JSON (production) or console (development) output."""
    settings = get_settings()

    shared_processors = [
        structlog.contextvars.merge_contextvars,
        structlog.stdlib.add_log_level,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.UnicodeDecoder(),
    ]

    if settings.LOG_FORMAT == "json":
        renderer = structlog.processors.JSONRenderer()
    else:
        renderer = structlog.dev.ConsoleRenderer()

    import logging

    log_level_map = {
        "debug": logging.DEBUG,
        "info": logging.INFO,
        "warning": logging.WARNING,
        "error": logging.ERROR,
        "critical": logging.CRITICAL,
    }

    structlog.configure(
        processors=[
            *shared_processors,
            structlog.processors.format_exc_info,
            renderer,
        ],
        wrapper_class=structlog.make_filtering_bound_logger(
            log_level_map.get(settings.LOG_LEVEL.lower(), logging.INFO)
        ),
        context_class=dict,
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=True,
    )


class RequestIDMiddleware(BaseHTTPMiddleware):
    """Middleware that generates a unique request ID per request.

    - Attaches it to request.state.request_id
    - Binds it to structlog context for all log lines during the request
    - Returns it in the X-Request-ID response header
    """

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        request_id = str(uuid.uuid4())
        request.state.request_id = request_id

        # Bind request_id to structlog context for this request
        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(
            request_id=request_id,
            method=request.method,
            path=str(request.url.path),
        )

        logger = structlog.get_logger()
        logger.info("request_started")

        response = await call_next(request)

        response.headers["X-Request-ID"] = request_id
        logger.info("request_completed", status_code=response.status_code)

        return response


def setup_logging_middleware(app: FastAPI) -> None:
    """Add all logging-related middleware to the FastAPI app."""
    app.add_middleware(RequestIDMiddleware)
