import uuid

from fastapi import APIRouter

from app.api.deps import DbSession
from app.core.errors import NotImplementedYet

router = APIRouter(prefix="/reports", tags=["reports"])


@router.post("/{analysis_id}/generate")
def generate_report(analysis_id: uuid.UUID, db: DbSession) -> dict:
    raise NotImplementedYet("PDF report generation lands in Phase 7")
