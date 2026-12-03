import uuid
from datetime import datetime

from sqlalchemy import DateTime, Float, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, JSONType, TimestampMixin, UUIDMixin
from app.models.enums import AnalysisStatus


class AnalysisRun(UUIDMixin, TimestampMixin, Base):
    """One audit. inputs_snapshot pins the exact artwork, rules and spec used."""

    __tablename__ = "analysis_runs"

    artwork_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("artworks.id", ondelete="CASCADE"), index=True
    )
    product_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("products.id", ondelete="SET NULL")
    )
    spec_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("product_specifications.id", ondelete="SET NULL")
    )
    status: Mapped[str] = mapped_column(
        String(32), default=AnalysisStatus.QUEUED.value, index=True
    )
    stage: Mapped[str] = mapped_column(String(64), default="queued")
    verdict: Mapped[str | None] = mapped_column(String(32))
    # Hash of artwork + rule versions + spec version. Makes re-runs idempotent.
    fingerprint: Mapped[str] = mapped_column(String(64), index=True, default="")
    inputs_snapshot: Mapped[dict] = mapped_column(JSONType, default=dict)
    error: Mapped[str | None] = mapped_column(String(4000))
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    findings: Mapped[list["Finding"]] = relationship(  # noqa: F821
        back_populates="analysis_run", cascade="all, delete-orphan"
    )
    fields: Mapped[list["ExtractedField"]] = relationship(
        back_populates="analysis_run", cascade="all, delete-orphan"
    )


class ExtractedField(UUIDMixin, TimestampMixin, Base):
    """A structured value read from the artwork, with its evidence location."""

    __tablename__ = "extracted_fields"

    analysis_run_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("analysis_runs.id", ondelete="CASCADE"), index=True
    )
    artwork_page_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("artwork_pages.id", ondelete="SET NULL")
    )
    field_name: Mapped[str] = mapped_column(String(64), index=True)
    value: Mapped[str | None] = mapped_column(String(2000))
    raw_text: Mapped[str | None] = mapped_column(String(4000))
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    bbox: Mapped[dict | None] = mapped_column(JSONType)
    source: Mapped[str] = mapped_column(String(32))

    analysis_run: Mapped[AnalysisRun] = relationship(back_populates="fields")
