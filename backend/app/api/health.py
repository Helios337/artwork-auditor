from fastapi import APIRouter
from sqlalchemy import text

from app.api.deps import DbSession
from app.core.config import settings
from app.extraction.llm_service import get_llm
from app.schemas.common import HealthResponse
from app.vision import ocr_engine

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
def health(db: DbSession) -> HealthResponse:
    try:
        db.execute(text("SELECT 1"))
        database = "ok"
    except Exception as exc:
        database = f"error: {exc.__class__.__name__}"

    llm = get_llm()
    engine = ocr_engine.get_ocr_engine()
    return HealthResponse(
        status="ok" if database == "ok" else "degraded",
        version=settings.app_version,
        database=database,
        storage=settings.storage_backend,
        llm="configured" if llm.available else "disabled",
        llm_model=llm.model if llm.available else None,
        ocr="configured" if engine.name != "none" else "disabled",
        ocr_engine=engine.name,
    )
