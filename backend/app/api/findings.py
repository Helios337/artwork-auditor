import uuid

from fastapi import APIRouter
from sqlalchemy import func, select

from app.api.deps import DbSession
from app.core.errors import NotFoundError
from app.models.analysis import AnalysisRun
from app.models.finding import Finding
from app.review.human_review import apply_decision, recompute_verdict, resolve_reviewer
from app.schemas.finding import FindingListResponse, FindingOut, FindingReviewRequest

router = APIRouter(prefix="/findings", tags=["findings"])


@router.get("/{analysis_id}", response_model=FindingListResponse)
def list_findings(analysis_id: uuid.UUID, db: DbSession) -> FindingListResponse:
    run = db.get(AnalysisRun, analysis_id)
    if run is None:
        raise NotFoundError("Analysis run not found")

    findings = list(
        db.scalars(
            select(Finding)
            .where(Finding.analysis_run_id == analysis_id)
            .order_by(Finding.severity.desc(), Finding.created_at)
        )
    )
    counts = dict(
        db.execute(
            select(Finding.status, func.count(Finding.id))
            .where(Finding.analysis_run_id == analysis_id)
            .group_by(Finding.status)
        ).all()
    )
    return FindingListResponse(
        analysis_id=analysis_id,
        verdict=run.verdict,
        counts=counts,
        items=[FindingOut.model_validate(f) for f in findings],
    )


@router.patch("/{finding_id}/review", response_model=FindingOut)
def review_finding(
    finding_id: uuid.UUID, payload: FindingReviewRequest, db: DbSession
) -> Finding:
    finding = db.get(Finding, finding_id)
    if finding is None:
        raise NotFoundError("Finding not found")

    reviewer = resolve_reviewer(db, payload.reviewer_email)
    apply_decision(
        db,
        finding,
        decision=payload.decision,
        note=payload.note,
        modified_value=payload.modified_value,
        reviewer=reviewer,
    )

    run = db.get(AnalysisRun, finding.analysis_run_id)
    if run is not None:
        run.verdict = recompute_verdict(db, run.id)

    db.commit()
    db.refresh(finding)
    return finding
