import uuid
from datetime import datetime

from app.schemas.common import ORMModel


class ReportOut(ORMModel):
    id: uuid.UUID
    analysis_run_id: uuid.UUID
    format: str
    content_hash: str
    created_at: datetime
    download_url: str | None = None
