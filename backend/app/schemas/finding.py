import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.common import EvidenceOut, ORMModel


class FindingOut(ORMModel):
    id: uuid.UUID
    analysis_run_id: uuid.UUID
    rule_id: uuid.UUID | None
    code: str
    title: str
    description: str
    expected: str | None
    detected: str | None
    severity: str
    confidence: float
    status: str
    recommended_fix: str | None
    evidence: list[EvidenceOut] = []
    created_at: datetime


class FindingReviewRequest(BaseModel):
    decision: str = Field(pattern="^(accept|reject|modify)$")
    note: str | None = None
    modified_value: str | None = None
    reviewer_email: str | None = None


class FindingListResponse(BaseModel):
    analysis_id: uuid.UUID
    verdict: str | None
    counts: dict[str, int]
    items: list[FindingOut]
