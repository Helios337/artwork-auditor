import uuid

from sqlalchemy import Float, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, JSONType, TimestampMixin, UUIDMixin
from app.models.enums import FindingStatus, Severity


class Finding(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "findings"

    analysis_run_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("analysis_runs.id", ondelete="CASCADE"), index=True
    )
    rule_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("rules.id", ondelete="SET NULL"), index=True
    )
    code: Mapped[str] = mapped_column(String(64))
    title: Mapped[str] = mapped_column(String(300))
    description: Mapped[str] = mapped_column(String(4000))
    expected: Mapped[str | None] = mapped_column(String(2000))
    detected: Mapped[str | None] = mapped_column(String(2000))
    severity: Mapped[str] = mapped_column(String(16), default=Severity.MEDIUM.value)
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    status: Mapped[str] = mapped_column(
        String(32), default=FindingStatus.OPEN.value, index=True
    )
    recommended_fix: Mapped[str | None] = mapped_column(String(2000))

    analysis_run: Mapped["AnalysisRun"] = relationship(back_populates="findings")  # noqa: F821
    evidence: Mapped[list["Evidence"]] = relationship(
        back_populates="finding", cascade="all, delete-orphan"
    )
    decisions: Mapped[list["ReviewDecision"]] = relationship(
        back_populates="finding", cascade="all, delete-orphan"
    )


class Evidence(UUIDMixin, TimestampMixin, Base):
    """Where on the artwork a finding is visible. Drives the UI highlight."""

    __tablename__ = "evidence"

    finding_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("findings.id", ondelete="CASCADE"), index=True
    )
    artwork_page_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("artwork_pages.id", ondelete="SET NULL")
    )
    bbox: Mapped[dict | None] = mapped_column(JSONType)
    snippet: Mapped[str | None] = mapped_column(String(2000))
    source_ref: Mapped[str | None] = mapped_column(String(512))

    finding: Mapped[Finding] = relationship(back_populates="evidence")


class ReviewDecision(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "review_decisions"

    finding_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("findings.id", ondelete="CASCADE"), index=True
    )
    reviewer_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    decision: Mapped[str] = mapped_column(String(16))
    note: Mapped[str | None] = mapped_column(String(2000))
    modified_value: Mapped[str | None] = mapped_column(String(2000))

    finding: Mapped[Finding] = relationship(back_populates="decisions")
