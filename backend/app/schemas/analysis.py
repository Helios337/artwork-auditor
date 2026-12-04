import uuid
from datetime import datetime

from pydantic import BaseModel

from app.schemas.common import ORMModel


class ExtractedFieldOut(ORMModel):
    id: uuid.UUID
    field_name: str
    value: str | None
    raw_text: str | None
    confidence: float
    bbox: dict | None
    source: str
    artwork_page_id: uuid.UUID | None


class AnalysisRunOut(ORMModel):
    id: uuid.UUID
    artwork_id: uuid.UUID
    status: str
    stage: str
    verdict: str | None
    error: str | None
    inputs_snapshot: dict
    started_at: datetime | None
    finished_at: datetime | None
    created_at: datetime


class AnalysisRunDetail(AnalysisRunOut):
    fields: list[ExtractedFieldOut] = []
    finding_counts: dict[str, int] = {}


class ComparisonRowOut(BaseModel):
    field: str
    label: str
    expected: str | None = None
    detected: str | None = None
    status: str
    note: str | None = None


class CompareResponse(BaseModel):
    analysis_id: uuid.UUID
    linked: bool
    summary: dict[str, int]
    items: list[ComparisonRowOut]


class AnalysisRunRequest(BaseModel):
    spec_id: uuid.UUID | None = None
    rulebook_ids: list[uuid.UUID] | None = None


class CheckOut(BaseModel):
    rule_id: uuid.UUID
    code: str
    requirement: str
    category: str
    severity: str
    status: str
    finding_id: uuid.UUID | None = None
    source_document: str
    source_page: str | None = None


class ChecksResponse(BaseModel):
    analysis_id: uuid.UUID
    verdict: str | None
    summary: dict[str, int]
    items: list[CheckOut]
