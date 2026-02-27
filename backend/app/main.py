"""DMS Backend API - FastAPI Application Entry Point."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application startup and shutdown lifecycle."""
    import structlog
    from app.core.logging import configure_logging
    from app.core.cache import connect_cache, disconnect_cache

    configure_logging()
    logger = structlog.get_logger()
    logger.info("app_starting", app_name=settings.APP_NAME, version=settings.APP_VERSION)

    # Connect to Redis cache (no-op when CACHE_URI is empty)
    await connect_cache(settings.CACHE_URI)

    yield

    await disconnect_cache()
    logger.info("app_shutting_down")


# Create FastAPI app
app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="Document Management System Backend API",
    docs_url=None if settings.is_production else "/docs",
    redoc_url=None if settings.is_production else "/redoc",
    lifespan=lifespan,
)

# ── CORS ─────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Logging Middleware ───────────────────────────────
from app.core.logging import setup_logging_middleware  # noqa: E402
setup_logging_middleware(app)

# ── Rate Limiting ────────────────────────────────────
from app.core.rate_limiter import setup_rate_limiting  # noqa: E402
setup_rate_limiting(app)

# ── Exception Handlers ───────────────────────────────
from app.core.exceptions import register_exception_handlers  # noqa: E402
register_exception_handlers(app)

# ── Security Headers (production) ────────────────────
if settings.is_production:
    from starlette.middleware.base import BaseHTTPMiddleware
    from fastapi import Request, Response

    class SecurityHeadersMiddleware(BaseHTTPMiddleware):
        async def dispatch(self, request: Request, call_next):
            response: Response = await call_next(request)
            response.headers["X-Content-Type-Options"] = "nosniff"
            response.headers["X-Frame-Options"] = "DENY"
            response.headers["Content-Security-Policy"] = "default-src 'none'"
            response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
            return response

    app.add_middleware(SecurityHeadersMiddleware)

# ── Routers ──────────────────────────────────────────
from app.api.v1.router import router as v1_router  # noqa: E402
app.include_router(v1_router)
