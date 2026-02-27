"""Unit tests for app.schemas — Pydantic model validation."""

import pytest
from pydantic import ValidationError

from app.schemas.auth import LoginRequest, PasswordChangeRequest, RefreshRequest
from app.schemas.common import PaginationParams
from app.schemas.division import DivisionCreate
from app.schemas.file import RejectionRequest
from app.schemas.folder import FolderCreate
from app.schemas.user import UserCreate


class TestLoginRequest:
    def test_valid(self):
        r = LoginRequest(username="admin", password="pass123")
        assert r.username == "admin"

    def test_empty_username_rejected(self):
        with pytest.raises(ValidationError):
            LoginRequest(username="", password="pass")

    def test_missing_password(self):
        with pytest.raises(ValidationError):
            LoginRequest(username="admin")


class TestPasswordChangeRequest:
    def test_valid(self):
        r = PasswordChangeRequest(current_password="old", new_password="newpass88")
        assert r.new_password == "newpass88"

    def test_short_new_password(self):
        with pytest.raises(ValidationError, match="at least 8"):
            PasswordChangeRequest(current_password="old", new_password="short")


class TestUserCreate:
    def test_valid(self):
        u = UserCreate(
            username="john", email="john@test.com",
            password="Secret123!", full_name="John Doe", role_id=1,
        )
        assert u.email == "john@test.com"

    def test_invalid_email(self):
        with pytest.raises(ValidationError):
            UserCreate(
                username="john", email="not-an-email",
                password="Secret123!", full_name="John", role_id=1,
            )

    def test_short_username(self):
        with pytest.raises(ValidationError):
            UserCreate(
                username="ab", email="a@b.com",
                password="Secret123!", full_name="A B", role_id=1,
            )

    def test_short_password(self):
        with pytest.raises(ValidationError):
            UserCreate(
                username="john", email="john@test.com",
                password="short", full_name="John Doe", role_id=1,
            )


class TestDivisionCreate:
    def test_valid(self):
        d = DivisionCreate(name="Engineering")
        assert d.name == "Engineering"

    def test_empty_name(self):
        with pytest.raises(ValidationError):
            DivisionCreate(name="")


class TestFolderCreate:
    def test_valid_root(self):
        f = FolderCreate(name="Reports")
        assert f.parent_folder_id is None

    def test_valid_nested(self):
        f = FolderCreate(name="Q1", parent_folder_id=5)
        assert f.parent_folder_id == 5


class TestRejectionRequest:
    def test_valid(self):
        r = RejectionRequest(reason="This file has incorrect formatting and data")
        assert len(r.reason) > 10

    def test_reason_too_short(self):
        with pytest.raises(ValidationError, match="at least 10"):
            RejectionRequest(reason="bad")


class TestPaginationParams:
    def test_defaults(self):
        p = PaginationParams()
        assert p.page == 1
        assert p.per_page == 20
        assert p.sort_order == "desc"

    def test_page_zero_rejected(self):
        with pytest.raises(ValidationError):
            PaginationParams(page=0)

    def test_per_page_over_100_rejected(self):
        with pytest.raises(ValidationError):
            PaginationParams(per_page=200)

    def test_invalid_sort_order(self):
        with pytest.raises(ValidationError):
            PaginationParams(sort_order="random")
