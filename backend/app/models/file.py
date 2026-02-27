"""DMS Backend API - File ORM Model."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Optional

from sqlalchemy import DateTime, ForeignKey, Integer, String, func
from sqlalchemy.ext.asyncio import AsyncAttrs
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models import Base

if TYPE_CHECKING:
    from app.models.division import Division
    from app.models.folder import Folder
    from app.models.user import User


class File(AsyncAttrs, Base):
    """Uploaded documents with approval workflow support.

    Status flow: pending → approved | rejected (terminal states).
    File path is server-side only and never exposed in API responses.
    """

    __tablename__ = "files"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(300), nullable=False)
    original_filename: Mapped[str] = mapped_column(String(500), nullable=False)
    file_type: Mapped[str] = mapped_column(String(10), nullable=False)  # PDF, DOCX, XLSX
    file_path: Mapped[str] = mapped_column(String(1000), nullable=False)  # Server-side only
    file_size: Mapped[int] = mapped_column(Integer, nullable=False)  # bytes

    folder_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("folders.id", ondelete="CASCADE"), nullable=False, index=True
    )
    division_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("divisions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    uploaded_by: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=False, index=True
    )

    # Approval fields
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="pending", index=True
    )  # pending, approved, rejected
    approved_by: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    approved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    rejection_reason: Mapped[Optional[str]] = mapped_column(String(2000), nullable=True)

    # Integrity
    checksum: Mapped[str] = mapped_column(String(64), nullable=False)  # SHA-256

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    # Relationships
    folder: Mapped["Folder"] = relationship("Folder", back_populates="files", lazy="selectin")
    division: Mapped["Division"] = relationship("Division", back_populates="files", lazy="selectin")
    uploader: Mapped["User"] = relationship("User", foreign_keys=[uploaded_by], lazy="selectin")
    approver: Mapped[Optional["User"]] = relationship(
        "User", foreign_keys=[approved_by], lazy="selectin"
    )

    def __repr__(self) -> str:
        return f"<File(id={self.id}, name='{self.name}', status='{self.status}')>"
