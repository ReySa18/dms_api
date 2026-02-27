"""DMS Backend API - Folder ORM Model."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, List, Optional

from sqlalchemy import DateTime, ForeignKey, Integer, String, UniqueConstraint, func
from sqlalchemy.ext.asyncio import AsyncAttrs
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models import Base

if TYPE_CHECKING:
    from app.models.division import Division
    from app.models.file import File
    from app.models.user import User


class Folder(AsyncAttrs, Base):
    """Hierarchical folders within a division.

    Supports unlimited nesting via self-referential parent_folder_id.
    `path` is a denormalized computed string for fast breadcrumb rendering.
    """

    __tablename__ = "folders"
    __table_args__ = (
        UniqueConstraint("name", "parent_folder_id", "division_id", name="uq_folder_name_parent_division"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)

    division_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("divisions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    parent_folder_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("folders.id", ondelete="CASCADE"), nullable=True, index=True
    )
    path: Mapped[str] = mapped_column(String(2000), nullable=False, default="/")

    created_by: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    # Relationships
    division: Mapped["Division"] = relationship("Division", back_populates="folders", lazy="selectin")
    parent: Mapped[Optional["Folder"]] = relationship(
        "Folder", remote_side="Folder.id", back_populates="children", lazy="selectin"
    )
    children: Mapped[List["Folder"]] = relationship(
        "Folder", back_populates="parent", lazy="selectin"
    )
    files: Mapped[List["File"]] = relationship("File", back_populates="folder", lazy="selectin")
    creator: Mapped["User"] = relationship("User", lazy="selectin")

    def __repr__(self) -> str:
        return f"<Folder(id={self.id}, name='{self.name}', path='{self.path}')>"
