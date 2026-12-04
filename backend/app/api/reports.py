import uuid

from fastapi import APIRouter, Response

from app.api.deps import DbSession, StorageDep
from app.core.errors import NotFoundError
from app.models.analysis import AnalysisRun
from app.models.report import Report
from app.schemas.report import ReportOut
from app.services import report_service

router = APIRouter(prefix="/reports", tags=["reports"])


def _out(report: Report) -> ReportOut:
    return ReportOut(
        id=report.id,
        analysis_run_id=report.analysis_run_id,
        format=report.format,
        content_hash=report.content_hash,
        created_at=report.created_at,
        download_url=f"/api/reports/{report.analysis_run_id}/download",
    )


@router.post("/{analysis_id}/generate", response_model=ReportOut, status_code=201)
def generate_report(
    analysis_id: uuid.UUID, db: DbSession, storage: StorageDep
) -> ReportOut:
    run = db.get(AnalysisRun, analysis_id)
    if run is None:
        raise NotFoundError("Analysis run not found")
    if run.status != "succeeded":
        raise NotFoundError("Report is only available after a completed audit")
    return _out(report_service.generate(db, storage, analysis_id))


@router.get("/{analysis_id}", response_model=ReportOut)
def get_report(analysis_id: uuid.UUID, db: DbSession) -> ReportOut:
    report = report_service.latest(db, analysis_id)
    if report is None:
        raise NotFoundError("No report generated yet")
    return _out(report)


@router.get("/{analysis_id}/download")
def download_report(analysis_id: uuid.UUID, db: DbSession, storage: StorageDep) -> Response:
    report = report_service.latest(db, analysis_id)
    if report is None:
        raise NotFoundError("No report generated yet")
    return Response(
        content=storage.read(report.storage_key),
        media_type="application/pdf",
        headers={
            "content-disposition": f'attachment; filename="audit-{analysis_id}.pdf"'
        },
    )
