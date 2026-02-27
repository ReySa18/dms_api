"""DMS Backend API - Redis Cache Client."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any, Optional

import structlog

logger = structlog.get_logger()

# ── TTL Constants (seconds) ───────────────────────────────────────────────────
TTL_USER: int = 60           # User + role + permissions — short for security
TTL_PERMISSIONS: int = 300   # All permissions list — changes infrequently
TTL_DIVISION_STATS: int = 120  # Division stats counts — acceptable 2-min staleness

# ── Global Redis client (set by connect_cache at startup) ─────────────────────
_redis: Any = None  # redis.asyncio.Redis | None


async def connect_cache(uri: str) -> None:
    """Connect to Redis cache. Called once during app lifespan startup."""
    global _redis
    if not uri:
        logger.info("cache_disabled", reason="CACHE_URI is empty — caching skipped")
        return
    try:
        import redis.asyncio as aioredis  # noqa: PLC0415

        _redis = aioredis.from_url(uri, decode_responses=True, encoding="utf-8")
        await _redis.ping()
        logger.info("cache_connected", uri=uri)
    except Exception as exc:
        logger.warning("cache_connect_failed", error=str(exc))
        _redis = None


async def disconnect_cache() -> None:
    """Disconnect from Redis. Called during app lifespan shutdown."""
    global _redis
    if _redis is not None:
        await _redis.aclose()
        _redis = None
        logger.info("cache_disconnected")


def is_cache_enabled() -> bool:
    """Return True if the Redis cache connection is active."""
    return _redis is not None


# ── Generic helpers ───────────────────────────────────────────────────────────

async def cache_get(key: str) -> Optional[Any]:
    """Return JSON-decoded value from cache, or None on miss / error."""
    if _redis is None:
        return None
    try:
        raw = await _redis.get(key)
        return json.loads(raw) if raw is not None else None
    except Exception as exc:
        logger.warning("cache_get_error", key=key, error=str(exc))
        return None


async def cache_set(key: str, value: Any, ttl: int) -> None:
    """Serialize value to JSON and persist in cache with TTL (seconds)."""
    if _redis is None:
        return
    try:
        await _redis.set(key, json.dumps(value, default=str), ex=ttl)
    except Exception as exc:
        logger.warning("cache_set_error", key=key, error=str(exc))


async def cache_delete(*keys: str) -> None:
    """Delete one or more keys from cache. Missing keys are silently ignored."""
    if _redis is None or not keys:
        return
    try:
        await _redis.delete(*keys)
    except Exception as exc:
        logger.warning("cache_delete_error", keys=keys, error=str(exc))


# ── User cache ────────────────────────────────────────────────────────────────

def _user_key(user_id: int) -> str:
    return f"user:{user_id}"


def _serialize_user(user: Any) -> dict:
    """Serialize a User ORM object (with loaded role/permissions/division) to a plain dict."""

    def dt_iso(val: Optional[datetime]) -> Optional[str]:
        return val.isoformat() if val else None

    permissions_data: list[dict] = []
    if user.role and user.role.permissions:
        for p in user.role.permissions:
            permissions_data.append(
                {"id": p.id, "module": p.module, "action": p.action, "description": p.description}
            )

    role_data: Optional[dict] = None
    if user.role:
        role_data = {
            "id": user.role.id,
            "name": user.role.name,
            "description": user.role.description,
            "is_superadmin": user.role.is_superadmin,
        }

    division_data: Optional[dict] = None
    if user.division:
        division_data = {"id": user.division.id, "name": user.division.name}

    return {
        "id": user.id,
        "username": user.username,
        "email": user.email,
        "password_hash": user.password_hash,
        "full_name": user.full_name,
        "role_id": user.role_id,
        "division_id": user.division_id,
        "is_active": user.is_active,
        "last_login_at": dt_iso(user.last_login_at),
        "failed_login_attempts": user.failed_login_attempts,
        "locked_until": dt_iso(user.locked_until),
        "created_at": dt_iso(user.created_at),
        "updated_at": dt_iso(user.updated_at),
        "role": role_data,
        "permissions": permissions_data,
        "division": division_data,
    }


def _deserialize_user(data: dict) -> Any:
    """Reconstruct a detached (transient) User ORM instance from a cached dict.

    The returned object is NOT attached to any SQLAlchemy session — it is safe
    for read-only use in request handlers and permission checks.
    """
    from app.models.division import Division  # noqa: PLC0415
    from app.models.permission import Permission  # noqa: PLC0415
    from app.models.role import Role  # noqa: PLC0415
    from app.models.user import User  # noqa: PLC0415

    def parse_dt(val: Optional[str]) -> Optional[datetime]:
        if not val:
            return None
        dt = datetime.fromisoformat(val)
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)

    # Build transient User instance with all scalar fields
    user = User(
        id=data["id"],
        username=data["username"],
        email=data["email"],
        password_hash=data["password_hash"],
        full_name=data["full_name"],
        role_id=data["role_id"],
        division_id=data.get("division_id"),
        is_active=data["is_active"],
        last_login_at=parse_dt(data.get("last_login_at")),
        failed_login_attempts=data.get("failed_login_attempts", 0),
        locked_until=parse_dt(data.get("locked_until")),
        created_at=parse_dt(data.get("created_at")),
        updated_at=parse_dt(data.get("updated_at")),
    )

    # Build transient Role with its permissions collection
    role_data = data.get("role")
    if role_data:
        role = Role(
            id=role_data["id"],
            name=role_data["name"],
            description=role_data.get("description"),
            is_superadmin=role_data["is_superadmin"],
        )
        role.permissions = [
            Permission(
                id=p["id"],
                module=p["module"],
                action=p["action"],
                description=p.get("description"),
            )
            for p in data.get("permissions", [])
        ]
        # Assigning user.role also wires the back-populates (role.users) via
        # SQLAlchemy instrumentation — no session needed for transient instances.
        user.role = role

    # Build transient Division (only fields accessed downstream)
    division_data = data.get("division")
    if division_data:
        division = Division(id=division_data["id"], name=division_data["name"])
        user.division = division

    return user


async def get_cached_user(user_id: int) -> Optional[Any]:
    """Load and deserialize a User from cache. Returns None on miss."""
    data = await cache_get(_user_key(user_id))
    if data is None:
        return None
    return _deserialize_user(data)


async def set_cached_user(user: Any) -> None:
    """Serialize and store a User object in cache."""
    await cache_set(_user_key(user.id), _serialize_user(user), TTL_USER)


async def invalidate_user_cache(user_id: int) -> None:
    """Evict a specific user's cache entry."""
    await cache_delete(_user_key(user_id))


# ── Permissions cache ─────────────────────────────────────────────────────────

_PERMISSIONS_KEY = "permissions:all"


async def get_cached_permissions() -> Optional[list]:
    """Return cached full permissions list, or None on miss."""
    return await cache_get(_PERMISSIONS_KEY)


async def set_cached_permissions(permissions: list) -> None:
    """Store the full permissions list in cache."""
    await cache_set(_PERMISSIONS_KEY, permissions, TTL_PERMISSIONS)


async def invalidate_permissions_cache() -> None:
    """Evict the permissions list cache entry."""
    await cache_delete(_PERMISSIONS_KEY)


# ── Division stats cache ──────────────────────────────────────────────────────

def _division_stats_key(division_id: int) -> str:
    return f"division:{division_id}:stats"


async def get_cached_division_stats(division_id: int) -> Optional[dict]:
    """Return cached stats for a division, or None on miss."""
    return await cache_get(_division_stats_key(division_id))


async def set_cached_division_stats(division_id: int, stats: dict) -> None:
    """Store division stats (folder_count, file_count, user_count) in cache."""
    await cache_set(_division_stats_key(division_id), stats, TTL_DIVISION_STATS)


async def invalidate_division_stats(division_id: int) -> None:
    """Evict cached stats for a division."""
    await cache_delete(_division_stats_key(division_id))
