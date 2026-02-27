"""Integration tests for auth endpoints (POST /auth/login, GET /auth/me, etc.)."""

import pytest
from tests.helpers import seed_role_and_user, get_auth_token, auth_headers


class TestAuthLogin:
    """POST /api/v1/auth/login"""

    async def test_login_success(self, client, db_session):
        await seed_role_and_user(db_session, "admin1")
        resp = await client.post(
            "/api/v1/auth/login",
            json={"username": "admin1", "password": "TestPass123!"},
        )
        assert resp.status_code == 200
        data = resp.json()["data"]
        assert "access_token" in data
        assert "refresh_token" in data
        assert data["token_type"] == "bearer"
        assert data["expires_in"] > 0

    async def test_login_wrong_password(self, client, db_session):
        await seed_role_and_user(db_session, "admin2")
        resp = await client.post(
            "/api/v1/auth/login",
            json={"username": "admin2", "password": "WrongPassword"},
        )
        assert resp.status_code == 401
        assert resp.json()["error"]["code"] == "UNAUTHORIZED"

    async def test_login_nonexistent_user(self, client, db_session):
        resp = await client.post(
            "/api/v1/auth/login",
            json={"username": "ghost", "password": "whatever"},
        )
        assert resp.status_code == 401

    async def test_login_empty_body(self, client):
        resp = await client.post("/api/v1/auth/login", json={})
        assert resp.status_code == 422

    async def test_login_returns_request_id(self, client, db_session):
        await seed_role_and_user(db_session, "admin3")
        resp = await client.post(
            "/api/v1/auth/login",
            json={"username": "admin3", "password": "TestPass123!"},
        )
        assert resp.json()["meta"]["request_id"] is not None


class TestAuthMe:
    """GET /api/v1/auth/me"""

    async def test_me_returns_profile(self, client, db_session):
        await seed_role_and_user(db_session, "meuser")
        token = await get_auth_token(client, "meuser")
        resp = await client.get("/api/v1/auth/me", headers=auth_headers(token))
        assert resp.status_code == 200
        data = resp.json()["data"]
        assert data["username"] == "meuser"
        assert data["email"] == "meuser@dms-example.com"
        assert data["is_superadmin"] is True
        assert data["role_name"] == "Role_meuser"
        assert data["division_name"] == "Div_meuser"

    async def test_me_unauthenticated(self, client):
        resp = await client.get("/api/v1/auth/me")
        assert resp.status_code == 401

    async def test_me_invalid_token(self, client):
        resp = await client.get(
            "/api/v1/auth/me", headers=auth_headers("invalid.jwt.token")
        )
        assert resp.status_code == 401


class TestAuthChangePassword:
    """PUT /api/v1/auth/me/password"""

    async def test_change_password_success(self, client, db_session):
        await seed_role_and_user(db_session, "pwduser")
        token = await get_auth_token(client, "pwduser")
        resp = await client.put(
            "/api/v1/auth/me/password",
            json={"current_password": "TestPass123!", "new_password": "NewPass456!"},
            headers=auth_headers(token),
        )
        assert resp.status_code == 200
        assert "changed" in resp.json()["message"].lower()

        # Verify new password works
        resp2 = await client.post(
            "/api/v1/auth/login",
            json={"username": "pwduser", "password": "NewPass456!"},
        )
        assert resp2.status_code == 200

    async def test_wrong_current_password(self, client, db_session):
        await seed_role_and_user(db_session, "pwduser2")
        token = await get_auth_token(client, "pwduser2")
        resp = await client.put(
            "/api/v1/auth/me/password",
            json={"current_password": "WrongOld", "new_password": "NewPass456!"},
            headers=auth_headers(token),
        )
        assert resp.status_code == 400


class TestAuthRefresh:
    """POST /api/v1/auth/refresh"""

    async def test_refresh_success(self, client, db_session):
        await seed_role_and_user(db_session, "refuser")
        login_resp = await client.post(
            "/api/v1/auth/login",
            json={"username": "refuser", "password": "TestPass123!"},
        )
        refresh_token = login_resp.json()["data"]["refresh_token"]

        resp = await client.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": refresh_token},
        )
        assert resp.status_code == 200
        assert "access_token" in resp.json()["data"]

    async def test_refresh_invalid_token(self, client):
        resp = await client.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": "invalid.token.here"},
        )
        assert resp.status_code == 401


class TestAuthLogout:
    """POST /api/v1/auth/logout"""

    async def test_logout_success(self, client, db_session):
        await seed_role_and_user(db_session, "logoutuser")
        login_resp = await client.post(
            "/api/v1/auth/login",
            json={"username": "logoutuser", "password": "TestPass123!"},
        )
        data = login_resp.json()["data"]
        resp = await client.post(
            "/api/v1/auth/logout",
            json={"refresh_token": data["refresh_token"]},
            headers=auth_headers(data["access_token"]),
        )
        assert resp.status_code == 200
