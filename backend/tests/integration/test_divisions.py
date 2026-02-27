"""Integration tests for division and health endpoints."""

import pytest
from tests.helpers import seed_role_and_user, get_auth_token, auth_headers

from app.core.security import hash_password
from app.models.division import Division
from app.models.permission import Permission
from app.models.role import Role
from app.models.user import User


async def seed_with_division_perms(db):
    """Seed a superadmin user with Division permissions."""
    perms = []
    for module in ["Division", "File", "Folder", "User", "Role", "AuditLog"]:
        for action in ["Create", "Browse", "Edit", "Delete"]:
            p = Permission(module=module, action=action, description=f"{action} {module}")
            db.add(p)
            perms.append(p)
    await db.flush()

    role = Role(name="Admin", is_superadmin=True)
    role.permissions = perms
    db.add(role)
    await db.flush()

    division = Division(name="Engineering", description="Eng team")
    db.add(division)
    await db.flush()

    user = User(
        username="divadmin", email="div@dms-example.com",
        password_hash=hash_password("DivPass123!"), full_name="Div Admin",
        role_id=role.id, division_id=division.id, is_active=True,
    )
    db.add(user)
    await db.flush()
    await db.commit()
    return user, role, division


class TestHealth:
    """GET /api/v1/health"""

    async def test_health(self, client):
        resp = await client.get("/api/v1/health")
        assert resp.status_code == 200
        assert resp.json()["status"] == "ok"

    async def test_readiness(self, client):
        resp = await client.get("/api/v1/health/ready")
        assert resp.status_code == 200
        assert resp.json()["status"] == "ok"


class TestDivisionList:
    """GET /api/v1/divisions"""

    async def test_list_divisions(self, client, db_session):
        await seed_with_division_perms(db_session)
        token = await get_auth_token(client, "divadmin", "DivPass123!")
        resp = await client.get("/api/v1/divisions", headers=auth_headers(token))
        assert resp.status_code == 200
        assert isinstance(resp.json()["data"], list)

    async def test_list_unauthenticated(self, client):
        resp = await client.get("/api/v1/divisions")
        assert resp.status_code == 401


class TestDivisionCRUD:
    """POST/GET/PUT/DELETE /api/v1/divisions"""

    async def test_create_division(self, client, db_session):
        await seed_with_division_perms(db_session)
        token = await get_auth_token(client, "divadmin", "DivPass123!")
        resp = await client.post(
            "/api/v1/divisions",
            json={"name": "Marketing", "description": "Marketing dept"},
            headers=auth_headers(token),
        )
        assert resp.status_code == 201
        data = resp.json()["data"]
        assert data["name"] == "Marketing"

    async def test_get_division(self, client, db_session):
        _, _, division = await seed_with_division_perms(db_session)
        token = await get_auth_token(client, "divadmin", "DivPass123!")
        resp = await client.get(
            f"/api/v1/divisions/{division.id}",
            headers=auth_headers(token),
        )
        assert resp.status_code == 200

    async def test_update_division(self, client, db_session):
        _, _, division = await seed_with_division_perms(db_session)
        token = await get_auth_token(client, "divadmin", "DivPass123!")
        resp = await client.put(
            f"/api/v1/divisions/{division.id}",
            json={"name": "Engineering V2", "description": "Updated"},
            headers=auth_headers(token),
        )
        assert resp.status_code == 200

    async def test_delete_division(self, client, db_session):
        await seed_with_division_perms(db_session)
        token = await get_auth_token(client, "divadmin", "DivPass123!")
        # Create a division to delete (can't delete the one user is in)
        create_resp = await client.post(
            "/api/v1/divisions",
            json={"name": "ToDelete"},
            headers=auth_headers(token),
        )
        div_id = create_resp.json()["data"]["id"]
        resp = await client.delete(
            f"/api/v1/divisions/{div_id}",
            headers=auth_headers(token),
        )
        assert resp.status_code == 200


class TestNotifications:
    """GET /api/v1/notifications"""

    async def test_list_notifications(self, client, db_session):
        await seed_with_division_perms(db_session)
        token = await get_auth_token(client, "divadmin", "DivPass123!")
        resp = await client.get("/api/v1/notifications", headers=auth_headers(token))
        assert resp.status_code == 200
        assert isinstance(resp.json()["data"], list)

    async def test_unread_count(self, client, db_session):
        await seed_with_division_perms(db_session)
        token = await get_auth_token(client, "divadmin", "DivPass123!")
        resp = await client.get("/api/v1/notifications/count", headers=auth_headers(token))
        assert resp.status_code == 200
        assert "unread_count" in resp.json()["data"]
