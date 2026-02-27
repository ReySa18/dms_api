"""Integration tests for user management endpoints."""

import pytest
from tests.helpers import seed_role_and_user, get_auth_token, auth_headers

from app.core.security import hash_password
from app.models.division import Division
from app.models.permission import Permission
from app.models.role import Role
from app.models.user import User


async def seed_full_rbac(db):
    """Seed permissions, a superadmin role, division, and admin user."""
    # Create all required permissions
    perms = []
    for module in ["User", "Role", "Division", "File", "Folder", "AuditLog"]:
        for action in ["Create", "Browse", "Edit", "Delete"]:
            p = Permission(module=module, action=action, description=f"{action} {module}")
            db.add(p)
            perms.append(p)
    await db.flush()

    role = Role(name="SuperAdmin", is_superadmin=True)
    role.permissions = perms
    db.add(role)
    await db.flush()

    division = Division(name="HQ", description="Headquarters")
    db.add(division)
    await db.flush()

    user = User(
        username="superadmin", email="super@dms-example.com",
        password_hash=hash_password("Admin123!"), full_name="Super Admin",
        role_id=role.id, division_id=division.id, is_active=True,
    )
    db.add(user)
    await db.flush()
    await db.commit()
    return user, role, division


class TestUserList:
    """GET /api/v1/users"""

    async def test_list_users_authenticated(self, client, db_session):
        user, _, _ = await seed_full_rbac(db_session)
        token = await get_auth_token(client, "superadmin", "Admin123!")
        resp = await client.get("/api/v1/users", headers=auth_headers(token))
        assert resp.status_code == 200
        data = resp.json()
        assert isinstance(data["data"], list)
        assert len(data["data"]) >= 1
        assert data["meta"]["total"] >= 1

    async def test_list_users_unauthenticated(self, client):
        resp = await client.get("/api/v1/users")
        assert resp.status_code == 401


class TestUserCreate:
    """POST /api/v1/users"""

    async def test_create_user(self, client, db_session):
        user, role, division = await seed_full_rbac(db_session)
        token = await get_auth_token(client, "superadmin", "Admin123!")
        resp = await client.post(
            "/api/v1/users",
            json={
                "username": "newuser", "email": "new@dms-example.com",
                "password": "NewPass123!", "full_name": "New User",
                "role_id": role.id, "division_id": division.id,
            },
            headers=auth_headers(token),
        )
        assert resp.status_code == 201
        data = resp.json()["data"]
        assert data["username"] == "newuser"
        assert data["email"] == "new@dms-example.com"

    async def test_create_duplicate_username(self, client, db_session):
        user, role, division = await seed_full_rbac(db_session)
        token = await get_auth_token(client, "superadmin", "Admin123!")
        # Create first user
        await client.post(
            "/api/v1/users",
            json={
                "username": "dupuser", "email": "dup1@dms-example.com",
                "password": "Pass1234!", "full_name": "Dup 1",
                "role_id": role.id,
            },
            headers=auth_headers(token),
        )
        # Try duplicate
        resp = await client.post(
            "/api/v1/users",
            json={
                "username": "dupuser", "email": "dup2@dms-example.com",
                "password": "Pass1234!", "full_name": "Dup 2",
                "role_id": role.id,
            },
            headers=auth_headers(token),
        )
        assert resp.status_code == 409

    async def test_create_short_password_rejected(self, client, db_session):
        user, role, _ = await seed_full_rbac(db_session)
        token = await get_auth_token(client, "superadmin", "Admin123!")
        resp = await client.post(
            "/api/v1/users",
            json={
                "username": "shortpw", "email": "short@dms-example.com",
                "password": "abc", "full_name": "Short PW",
                "role_id": role.id,
            },
            headers=auth_headers(token),
        )
        assert resp.status_code == 422


class TestUserGetAndUpdate:
    """GET/PUT /api/v1/users/{id}"""

    async def test_get_user(self, client, db_session):
        user, _, _ = await seed_full_rbac(db_session)
        token = await get_auth_token(client, "superadmin", "Admin123!")
        resp = await client.get(f"/api/v1/users/{user.id}", headers=auth_headers(token))
        assert resp.status_code == 200
        assert resp.json()["data"]["username"] == "superadmin"

    async def test_get_nonexistent_user(self, client, db_session):
        await seed_full_rbac(db_session)
        token = await get_auth_token(client, "superadmin", "Admin123!")
        resp = await client.get("/api/v1/users/9999", headers=auth_headers(token))
        assert resp.status_code == 404

    async def test_update_user(self, client, db_session):
        user, _, _ = await seed_full_rbac(db_session)
        token = await get_auth_token(client, "superadmin", "Admin123!")
        resp = await client.put(
            f"/api/v1/users/{user.id}",
            json={"full_name": "Updated Name"},
            headers=auth_headers(token),
        )
        assert resp.status_code == 200
        assert resp.json()["data"]["full_name"] == "Updated Name"
