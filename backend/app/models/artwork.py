import uuid

from sqlalchemy import ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, JSONType, TimestampMixin, UUIDMixin
from app.models.enums import ArtworkStatus


class Artwork(UUIDMixin, TimestampMixin, Base):
    """An uploaded artwork file. The original bytes are never mutated."""

    __tablename__ = "artworks"

    product_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("products.id", ondelete="SET NULL"), index=True
    )
    uploaded_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    filename: Mapped[str] = mapped_column(String(512))
    content_type: Mapped[str] = mapped_column(String(128))
    size_bytes: Mapped[int] = mapped_column(Integer)
    content_hash: Mapped[str] = mapped_column(String(64), index=True)
    storage_key: Mapped[str] = mapped_column(String(1024))
    page_count: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(32), default=ArtworkStatus.UPLOADED.value)
    category: Mapped[str | None] = mapped_column(String(128))
    jurisdiction: Mapped[str | None] = mapped_column(String(64))

    pages: Mapped[list["ArtworkPage"]] = relationship(
        back_populates="artwork",
        cascade="all, delete-orphan",
        order_by="ArtworkPage.page_number",
    )


class ArtworkPage(UUIDMixin, TimestampMixin, Base):
    """A rendered page or panel. Coordinates are in pixels of the rendered image."""

    __tablename__ = "artwork_pages"
    __table_args__ = (UniqueConstraint("artwork_id", "page_number"),)

    artwork_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("artworks.id", ondelete="CASCADE"), index=True
    )
    page_number: Mapped[int] = mapped_column(Integer)
    width_px: Mapped[int] = mapped_column(Integer)
    height_px: Mapped[int] = mapped_column(Integer)
    dpi: Mapped[int | None] = mapped_column(Integer)
    storage_key: Mapped[str] = mapped_column(String(1024))
    # PDF-native text spans with font metadata, when available.
    native_text: Mapped[dict | None] = mapped_column(JSONType)
    ocr_text: Mapped[dict | None] = mapped_column(JSONType)

    artwork: Mapped[Artwork] = relationship(back_populates="pages")
