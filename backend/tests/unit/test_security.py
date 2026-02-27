"""Unit tests for app.core.security — password hashing & JWT tokens."""

import pytest
from datetime import timedelta
from jose import JWTError

from app.core.security import (
    create_access_token,
    create_refresh_token,
    hash_password,
    hash_refresh_token,
    verify_password,
    verify_token,
)


class TestPasswordHashing:
    """Tests for bcrypt password hashing."""

    def test_hash_password_returns_bcrypt_hash(self):
        hashed = hash_password("MySecret123")
        assert hashed.startswith("$2b$")
        assert len(hashed) == 60

    def test_verify_correct_password(self):
        hashed = hash_password("CorrectPassword")
        assert verify_password("CorrectPassword", hashed) is True

    def test_verify_wrong_password(self):
        hashed = hash_password("CorrectPassword")
        assert verify_password("WrongPassword", hashed) is False

    def test_hash_is_unique_per_call(self):
        h1 = hash_password("same")
        h2 = hash_password("same")
        assert h1 != h2  # different salts

    def test_empty_password(self):
        hashed = hash_password("")
        assert verify_password("", hashed) is True
        assert verify_password("notempty", hashed) is False

    def test_unicode_password(self):
        pwd = "pässwörd_日本語"
        hashed = hash_password(pwd)
        assert verify_password(pwd, hashed) is True


class TestJWTTokens:
    """Tests for JWT access/refresh token creation and verification."""

    def test_create_access_token(self):
        token = create_access_token({"sub": "1", "role_id": 1, "division_id": 1})
        assert isinstance(token, str)
        assert len(token) > 50

    def test_verify_access_token(self):
        token = create_access_token({"sub": "42", "role_id": 2, "division_id": 3})
        payload = verify_token(token, expected_type="access")
        assert payload["sub"] == "42"
        assert payload["role_id"] == 2
        assert payload["division_id"] == 3
        assert payload["type"] == "access"
        assert "jti" in payload
        assert "exp" in payload
        assert "iat" in payload

    def test_create_refresh_token(self):
        token = create_refresh_token({"sub": "1", "role_id": 1, "division_id": 1})
        payload = verify_token(token, expected_type="refresh")
        assert payload["type"] == "refresh"

    def test_wrong_token_type_raises(self):
        token = create_access_token({"sub": "1", "role_id": 1, "division_id": 1})
        with pytest.raises(JWTError, match="Expected refresh token"):
            verify_token(token, expected_type="refresh")

    def test_expired_token_raises(self):
        token = create_access_token(
            {"sub": "1", "role_id": 1, "division_id": 1},
            expires_delta=timedelta(seconds=-1),
        )
        with pytest.raises(JWTError):
            verify_token(token)

    def test_invalid_token_string_raises(self):
        with pytest.raises(JWTError):
            verify_token("not.a.valid.token")

    def test_custom_expiry(self):
        token = create_access_token(
            {"sub": "1", "role_id": 1, "division_id": 1},
            expires_delta=timedelta(hours=2),
        )
        payload = verify_token(token)
        # Token should be valid (no exception)
        assert payload["sub"] == "1"


class TestRefreshTokenHashing:
    """Tests for SHA-256 refresh token hashing."""

    def test_hash_is_hex_64_chars(self):
        result = hash_refresh_token("some-token-string")
        assert len(result) == 64
        assert all(c in "0123456789abcdef" for c in result)

    def test_same_input_same_hash(self):
        assert hash_refresh_token("abc") == hash_refresh_token("abc")

    def test_different_input_different_hash(self):
        assert hash_refresh_token("abc") != hash_refresh_token("xyz")
