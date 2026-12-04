import uuid

from fastapi import APIRouter

from app.api.deps import DbSession
from app.core.errors import NotFoundError
from app.models.analysis import AnalysisRun
from app.schemas.chat import ChatAnswer, ChatAskRequest
from app.services import chat_service

router = APIRouter(prefix="/chat", tags=["chat"])


@router.post("/{analysis_id}/ask", response_model=ChatAnswer)
def ask(analysis_id: uuid.UUID, payload: ChatAskRequest, db: DbSession) -> ChatAnswer:
    run = db.get(AnalysisRun, analysis_id)
    if run is None:
        raise NotFoundError("Analysis run not found")
    answer, citations, provider, model = chat_service.ask(db, run, payload.question)
    return ChatAnswer(answer=answer, citations=citations, provider=provider, model=model)
