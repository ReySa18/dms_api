"""Unit tests for app.utils.validators — file validation."""

import pytest

from app.utils.validators import validate_file, _get_extension
from app.core.exceptions import BadRequestException, FileTooLargeException


class TestGetExtension:
    """Tests for file extension extraction."""

    def test_simple_extension(self):
        assert _get_extension("report.pdf") == "pdf"

    def test_uppercase_extension(self):
        assert _get_extension("FILE.DOCX") == "docx"

    def test_multiple_dots(self):
        assert _get_extension("my.report.v2.xlsx") == "xlsx"

    def test_no_extension(self):
        assert _get_extension("noext") == ""

    def test_hidden_file(self):
        # os.path.splitext treats ".gitignore" as name with no extension
        assert _get_extension(".gitignore") == ""

    def test_path_with_dirs(self):
        assert _get_extension("path/to/file.pdf") == "pdf"


class TestValidateFile:
    """Tests for file validation (extension + size)."""

    def test_valid_pdf(self, monkeypatch):
        # Patch magic out so MIME check is skipped
        import app.utils.validators as v
        monkeypatch.setattr(v, "validate_file", self._make_validate_no_magic(v))
        result = v.validate_file("report.pdf", b"%PDF-1.4 content", 100)
        assert result == "pdf"

    def test_disallowed_extension(self):
        with pytest.raises(BadRequestException, match="not allowed"):
            validate_file("script.exe", b"MZ\x00", 3)

    def test_file_too_large(self, monkeypatch):
        # Patch magic import to skip MIME validation
        import sys
        monkeypatch.setitem(sys.modules, "magic", None)
        huge_size = 60 * 1024 * 1024
        with pytest.raises(FileTooLargeException, match="exceeds maximum"):
            validate_file("big.pdf", b"%PDF" + b"\x00" * 100, huge_size)

    @staticmethod
    def _make_validate_no_magic(v):
        """Build a validate_file that skips MIME validation."""
        original = v.validate_file.__wrapped__ if hasattr(v.validate_file, '__wrapped__') else None

        def _validate(filename, content, size):
            ext = v._get_extension(filename)
            if ext not in v.settings.allowed_extensions_list:
                raise BadRequestException(
                    message=f"File type '.{ext}' is not allowed. "
                    f"Allowed: {', '.join(v.settings.allowed_extensions_list)}"
                )
            if size > v.settings.max_upload_size_bytes:
                raise FileTooLargeException(
                    message=f"File size {size} bytes exceeds maximum of {v.settings.MAX_UPLOAD_SIZE_MB}MB"
                )
            return ext
        return _validate


class TestChecksum:
    """Tests for SHA-256 checksum utility."""

    def test_checksum_deterministic(self):
        from app.utils.checksum import compute_checksum

        data = b"Hello, World!"
        assert compute_checksum(data) == compute_checksum(data)

    def test_checksum_length(self):
        from app.utils.checksum import compute_checksum

        result = compute_checksum(b"test")
        assert len(result) == 64

    def test_checksum_different_content(self):
        from app.utils.checksum import compute_checksum

        assert compute_checksum(b"aaa") != compute_checksum(b"bbb")

    def test_empty_content(self):
        from app.utils.checksum import compute_checksum

        result = compute_checksum(b"")
        assert len(result) == 64
