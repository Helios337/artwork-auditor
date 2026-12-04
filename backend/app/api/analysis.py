import uuid

from fastapi import APIRouter, BackgroundTasks, status
from sqlalchemy import func, select

from app.api.deps import DbSession
from app.core.errors import NotFoundError
from app.models.analysis import AnalysisRun, ExtractedField
from app.models.finding import Finding
from app.schemas.analysis import (
    AnalysisRunDetail,
    AnalysisRunOut,
    AnalysisRunRequest,
    CheckOut,
    ChecksResponse,
    CompareResponse,
    ComparisonRowOut,
)
from app.services import analysis_service, check_service

router = APIRouter(prefix="/analysis", tags=["analysis"])


@router.post(
    "/{artwork_id}/run",
    response_model=AnalysisRunOut,
    status_code=status.HTTP_202_ACCEPTED,
)
def run_analysis(
    artwork_id: uuid.UUID,
    db: DbSession,
    background: BackgroundTasks,
    payload: AnalysisRunRequest | None = None,
) -> AnalysisRun:
    payload = payload or AnalysisRunRequest()
    run = analysis_service.create_run(
        db, artwork_id, spec_id=payload.spec_id, rulebook_ids=payload.rulebook_ids
    )
    if run.status == "queued":
        background.add_task(analysis_service.process_run, run.id)
    return run


@router.get("", response_model=list[AnalysisRunOut])
def list_analyses(db: DbSession, limit: int = 50, offset: int = 0) -> list[AnalysisRun]:
    stmt = (
        select(AnalysisRun)
        .order_by(AnalysisRun.created_at.desc())
        .limit(limit)
        .offset(offset)
    )
    return list(db.scalars(stmt))


@router.get("/{run_id}/checks", response_model=ChecksResponse)
def get_checks(run_id: uuid.UUID, db: DbSession) -> ChecksResponse:
    run = db.get(AnalysisRun, run_id)
    if run is None:
        raise NotFoundError("Analysis run not found")

    checks = check_service.build_checks(db, run)
    return ChecksResponse(
        analysis_id=run_id,
        verdict=run.verdict,
        summary=check_service.summarise(checks),
        items=[CheckOut(**check) for check in checks],
    )


@router.get("/{run_id}/compare", response_model=CompareResponse)
def get_comparison(run_id: uuid.UUID, db: DbSession) -> CompareResponse:
    run = db.get(AnalysisRun, run_id)
    if run is None:
        raise NotFoundError("Analysis run not found")

    rows = run.inputs_snapshot.get("comparison") or []
    summary = {"match": 0, "mismatch": 0, "missing": 0, "not_linked": 0}
    for row in rows:
        status = row.get("status", "not_linked")
        summary[status] = summary.get(status, 0) + 1

    return CompareResponse(
        analysis_id=run_id,
        linked=bool(run.spec_id),
        summary=summary,
        items=[ComparisonRowOut(**row) for row in rows],
    )


@router.get("/{run_id}", response_model=AnalysisRunDetail)
def get_analysis(run_id: uuid.UUID, db: DbSession) -> AnalysisRunDetail:
    run = db.get(AnalysisRun, run_id)
    if run is None:
        raise NotFoundError("Analysis run not found")

    fields = list(
        db.scalars(select(ExtractedField).where(ExtractedField.analysis_run_id == run_id))
    )
    counts = dict(
        db.execute(
            select(Finding.status, func.count(Finding.id))
            .where(Finding.analysis_run_id == run_id)
            .group_by(Finding.status)
        ).all()
    )
    return AnalysisRunDetail(
        **AnalysisRunOut.model_validate(run).model_dump(),
        fields=fields,
        finding_counts=counts,
    )
