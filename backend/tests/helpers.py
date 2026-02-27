"""Shared test helpers for seeding data in integration tests."""

from app.core.security import hash_password
from app.models.division import Division
from app.models.permission import Permission
from app.models.role import Role
from app.models.user import User


async def seed_role_and_user(db, username="testadmin", is_superadmin=True):
    """Create a role, division, and user for testing. Returns (user, role, division)."""
    # Create permission
    perm = Permission(module="File", action="Upload", description="Upload file")
    db.add(perm)
    await db.flush()

    # Create role
    role = Role(name=f"Role_{username}", is_superadmin=is_superadmin)
    role.permissions = [perm]
    db.add(role)
    await db.flush()

    # Create division
    division = Division(name=f"Div_{username}", description="Test division")
    db.add(division)
    await db.flush()

    # Create user
    user = User(
        username=username,
        email=f"{username}@dms-example.com",
        password_hash=hash_password("TestPass123!"),
        full_name=f"Test {username.title()}",
        role_id=role.id,
        division_id=division.id,
        is_active=True,
    )
    db.add(user)
    await db.flush()
    await db.commit()

    return user, role, division


async def get_auth_token(client, username="testadmin", password="TestPass123!"):
    """Login and return the access token."""
    resp = await client.post(
        "/api/v1/auth/login",
        json={"username": username, "password": password},
    )
    assert resp.status_code == 200, f"Login failed: {resp.text}"
    return resp.json()["data"]["access_token"]


def auth_headers(token):
    """Build Authorization headers."""
    return {"Authorization": f"Bearer {token}"}
