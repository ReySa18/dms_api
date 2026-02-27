"""DMS Backend API - Idempotent Seed Script.

Creates initial permissions, roles, divisions, and admin user.
Safe to run multiple times — uses 'get or create' pattern.
"""

from __future__ import annotations

import asyncio
import sys
import os

# Add the backend directory to the path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import async_session_factory, engine
from app.models import Base
from app.models.division import Division
from app.models.permission import Permission
from app.models.role import Role
from app.models.user import User
from app.core.security import hash_password


# ── Seed Data ────────────────────────────────────────

MODULES = ["Division", "Folder", "File", "User", "Role", "AuditLog", "Notification"]
ACTIONS = ["Create", "Browse", "Edit", "Delete", "Search", "Approve", "Export"]

STAFF_PERMISSIONS = [
    ("File", "Create"),  # upload
    ("File", "Browse"),
    ("File", "Search"),
    ("Folder", "Browse"),
    ("Division", "Browse"),
    ("Notification", "Browse"),
]

ADMIN_USER = {
    "username": "admin",
    "email": "admin@dms.local",
    "password": "Admin@123!",
    "full_name": "System Administrator",
}


async def seed_permissions(db: AsyncSession) -> dict:
    """Create all module × action permissions."""
    perm_map = {}
    for module in MODULES:
        for action in ACTIONS:
            result = await db.execute(
                select(Permission).where(
                    Permission.module == module,
                    Permission.action == action,
                )
            )
            perm = result.scalar_one_or_none()
            if not perm:
                perm = Permission(
                    module=module,
                    action=action,
                    description=f"{action} {module}",
                )
                db.add(perm)
                await db.flush()
            perm_map[(module, action)] = perm
    return perm_map


async def seed_roles(db: AsyncSession, perm_map: dict) -> dict:
    """Create Superadmin and Staff roles."""
    roles = {}

    # Superadmin — all permissions
    result = await db.execute(select(Role).where(Role.name == "Superadmin"))
    superadmin = result.scalar_one_or_none()
    if not superadmin:
        superadmin = Role(
            name="Superadmin",
            description="Full system access",
            is_superadmin=True,
        )
        superadmin.permissions = list(perm_map.values())
        db.add(superadmin)
        await db.flush()
    roles["Superadmin"] = superadmin

    # Staff — limited permissions
    result = await db.execute(select(Role).where(Role.name == "Staff"))
    staff = result.scalar_one_or_none()
    if not staff:
        staff = Role(
            name="Staff",
            description="Standard user with file upload and browse access",
            is_superadmin=False,
        )
        staff.permissions = [perm_map[key] for key in STAFF_PERMISSIONS if key in perm_map]
        db.add(staff)
        await db.flush()
    roles["Staff"] = staff

    return roles


async def seed_division(db: AsyncSession) -> Division:
    """Create the General division."""
    result = await db.execute(select(Division).where(Division.name == "General"))
    division = result.scalar_one_or_none()
    if not division:
        division = Division(name="General", description="Default division")
        db.add(division)
        await db.flush()
    return division


async def seed_admin_user(db: AsyncSession, role: Role, division: Division) -> User:
    """Create the admin user."""
    result = await db.execute(select(User).where(User.username == ADMIN_USER["username"]))
    user = result.scalar_one_or_none()
    if not user:
        user = User(
            username=ADMIN_USER["username"],
            email=ADMIN_USER["email"],
            password_hash=hash_password(ADMIN_USER["password"]),
            full_name=ADMIN_USER["full_name"],
            role_id=role.id,
            division_id=division.id,
            is_active=True,
        )
        db.add(user)
        await db.flush()
    return user


async def main():
    """Run the seed script."""
    print("=" * 50)
    print("DMS Backend — Seed Script")
    print("=" * 50)

    # Create tables if they don't exist (for SQLite dev)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with async_session_factory() as db:
        try:
            print("\n[1/4] Seeding permissions...")
            perm_map = await seed_permissions(db)
            print(f"  ✓ {len(perm_map)} permissions ready")

            print("\n[2/4] Seeding roles...")
            roles = await seed_roles(db, perm_map)
            print(f"  ✓ {len(roles)} roles ready")

            print("\n[3/4] Seeding division...")
            division = await seed_division(db)
            print(f"  ✓ Division '{division.name}' ready")

            print("\n[4/4] Seeding admin user...")
            admin = await seed_admin_user(db, roles["Superadmin"], division)
            print(f"  ✓ Admin user '{admin.username}' ready")

            await db.commit()

            print("\n" + "=" * 50)
            print("Seed completed successfully!")
            print(f"  Login: {ADMIN_USER['username']} / {ADMIN_USER['password']}")
            print("  ⚠ Change the admin password after first login!")
            print("=" * 50)

        except Exception as e:
            await db.rollback()
            print(f"\n✗ Seed failed: {e}")
            raise


if __name__ == "__main__":
    asyncio.run(main())
