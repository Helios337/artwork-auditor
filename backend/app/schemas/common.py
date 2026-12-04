import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class Message(BaseModel):
    detail: str


class HealthResponse(BaseModel):
    status: str
    version: str
    database: str
    storage: str
    llm: str = "disabled"
    llm_model: str | None = None
    ocr: str = "disabled"
    ocr_engine: str | None = None


class BBox(BaseModel):
    """Pixel coordinates on the rendered page image."""

    x0: float
    y0: float
    x1: float
    y1: float


class EvidenceOut(ORMModel):
    id: uuid.UUID
    artwork_page_id: uuid.UUID | None
    bbox: dict[str, Any] | None
    snippet: str | None
    source_ref: str | None


class ReviewDecisionOut(ORMModel):
    id: uuid.UUID
    decision: str
    note: str | None
    modified_value: str | None
    created_at: datetime


class Paginated(BaseModel):
    total: int
    items: list[Any]
