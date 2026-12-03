import uuid
from datetime import date, datetime

from pydantic import BaseModel, Field

from app.schemas.common import ORMModel


class RuleOut(ORMModel):
    id: uuid.UUID
    code: str
    category: str
    requirement: str
    source_document: str
    source_page: str | None
    source_section: str | None
    jurisdiction: str
    product_category: str | None
    effective_date: date | None
    severity: str
    validation_method: str
    approval_status: str
    version: int
    params: dict


class RulebookOut(ORMModel):
    id: uuid.UUID
    title: str
    jurisdiction: str
    product_category: str | None
    source_filename: str
    content_hash: str
    status: str
    version: int
    created_at: datetime
    rule_count: int = 0
    extraction_method: str | None = None


class RulebookDetail(RulebookOut):
    rules: list[RuleOut] = []


class RulebookUploadMeta(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    jurisdiction: str = Field(min_length=1, max_length=64)
    product_category: str | None = None
    notes: str | None = None


class RuleCreate(BaseModel):
    code: str
    category: str
    requirement: str
    source_document: str
    source_page: str | None = None
    source_section: str | None = None
    jurisdiction: str
    product_category: str | None = None
    effective_date: date | None = None
    severity: str = "medium"
    validation_method: str = "deterministic"
    params: dict = {}


class RuleBulkCreate(BaseModel):
    rules: list[RuleCreate]
