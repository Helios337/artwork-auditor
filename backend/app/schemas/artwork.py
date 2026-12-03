import uuid
from datetime import datetime

from pydantic import BaseModel

from app.schemas.common import ORMModel


class ArtworkPageOut(ORMModel):
    id: uuid.UUID
    page_number: int
    width_px: int
    height_px: int
    dpi: int | None
    storage_key: str
    has_native_text: bool = False
    has_ocr_text: bool = False


class ArtworkOut(ORMModel):
    id: uuid.UUID
    filename: str
    content_type: str
    size_bytes: int
    content_hash: str
    page_count: int
    status: str
    category: str | None
    jurisdiction: str | None
    product_id: uuid.UUID | None
    created_at: datetime


class ArtworkDetail(ArtworkOut):
    pages: list[ArtworkPageOut] = []


class ArtworkUploadMeta(BaseModel):
    category: str | None = None
    jurisdiction: str | None = None
    product_id: uuid.UUID | None = None
