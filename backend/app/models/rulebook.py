import uuid
from datetime import date

from sqlalchemy import Date, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, JSONType, TimestampMixin, UUIDMixin
from app.models.enums import ApprovalStatus, Severity, ValidationMethod


class Rulebook(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "rulebooks"

    title: Mapped[str] = mapped_column(String(300))
    jurisdiction: Mapped[str] = mapped_column(String(64), index=True)
    product_category: Mapped[str | None] = mapped_column(String(128))
    source_filename: Mapped[str] = mapped_column(String(512))
    content_type: Mapped[str] = mapped_column(String(128))
    size_bytes: Mapped[int] = mapped_column(Integer)
    content_hash: Mapped[str] = mapped_column(String(64), index=True)
    storage_key: Mapped[str] = mapped_column(String(1024))
    status: Mapped[str] = mapped_column(String(32), default=ApprovalStatus.DRAFT.value)
    version: Mapped[int] = mapped_column(Integer, default=1)
    # How the rules were read: structured block format, LLM, or none.
    extraction_method: Mapped[str | None] = mapped_column(String(32))
    notes: Mapped[str | None] = mapped_column(String(2000))

    rules: Mapped[list["Rule"]] = relationship(
        back_populates="rulebook", cascade="all, delete-orphan"
    )


class Rule(UUIDMixin, TimestampMixin, Base):
    """A single checkable requirement. Only APPROVED rules may produce findings."""

    __tablename__ = "rules"
    __table_args__ = (UniqueConstraint("rulebook_id", "code", "version"),)

    rulebook_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("rulebooks.id", ondelete="CASCADE"), index=True
    )
    code: Mapped[str] = mapped_column(String(64), index=True)
    category: Mapped[str] = mapped_column(String(64))
    requirement: Mapped[str] = mapped_column(String(4000))
    source_document: Mapped[str] = mapped_column(String(512))
    source_page: Mapped[str | None] = mapped_column(String(64))
    source_section: Mapped[str | None] = mapped_column(String(256))
    jurisdiction: Mapped[str] = mapped_column(String(64), index=True)
    product_category: Mapped[str | None] = mapped_column(String(128))
    effective_date: Mapped[date | None] = mapped_column(Date)
    severity: Mapped[str] = mapped_column(String(16), default=Severity.MEDIUM.value)
    validation_method: Mapped[str] = mapped_column(
        String(32), default=ValidationMethod.DETERMINISTIC.value
    )
    approval_status: Mapped[str] = mapped_column(
        String(32), default=ApprovalStatus.DRAFT.value, index=True
    )
    version: Mapped[int] = mapped_column(Integer, default=1)
    # Validator-specific parameters, e.g. {"field": "net_quantity", "pattern": "..."}
    params: Mapped[dict] = mapped_column(JSONType, default=dict)
    content_hash: Mapped[str] = mapped_column(String(64))

    rulebook: Mapped[Rulebook] = relationship(back_populates="rules")
