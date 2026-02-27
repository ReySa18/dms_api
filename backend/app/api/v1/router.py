"""DMS Backend API - V1 Router Aggregator."""



from fastapi import APIRouter

from app.api.v1 import auth, users, roles, divisions, folders, files, approvals, audit_logs, notifications

router = APIRouter(prefix="/api/v1")

router.include_router(auth.router)
router.include_router(users.router)
router.include_router(roles.router)
router.include_router(divisions.router)
router.include_router(folders.router)
router.include_router(files.router)
router.include_router(approvals.router)
router.include_router(audit_logs.router)
router.include_router(notifications.router)


# ── Health & Observability ────────────────────────────

health_router = APIRouter(tags=["health"])


@health_router.get("/health", summary="Liveness probe")
async def health():
    return {"status": "ok"}


@health_router.get("/health/ready", summary="Readiness probe — checks DB")
async def readiness():
    from app.database import engine
    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        return {"status": "ok", "database": "connected"}
    except Exception as e:
        return {"status": "error", "database": str(e)}


from sqlalchemy import text  # noqa: E402

router.include_router(health_router)
