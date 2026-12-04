import hashlib
import logging
import uuid
from dataclasses import asdict

from sqlalchemy import delete, or_, select
from sqlalchemy.orm import Session

from app.comparison.product_comparator import compare
from app.core.config import settings
from app.core.errors import NotFoundError
from app.core.storage import get_storage
from app.extraction.field_extractor import extract
from app.extraction.visual_extractor import attach as attach_visual_facts
from app.models.analysis import AnalysisRun, ExtractedField
from app.models.artwork import Artwork, ArtworkPage
from app.models.base import utcnow
from app.models.enums import AnalysisStatus, ArtworkStatus, FindingStatus, Verdict
from app.models.finding import Evidence, Finding
from app.models.product import ProductSpecification
from app.models.rulebook import Rule
from app.rules.compliance_engine import evaluate
from app.vision import ocr_engine as ocr
from app.vision import pdf_parser

logger = logging.getLogger(__name__)


def _fingerprint(
    artwork: Artwork,
    spec_id: uuid.UUID | None,
    spec_hash: str,
    rules: list[Rule],
) -> str:
    parts = [
        artwork.content_hash,
        str(spec_id or ""),
        spec_hash,
        *sorted(f"{r.id}:{r.content_hash}" for r in rules),
    ]
    return hashlib.sha256("|".join(parts).encode()).hexdigest()


def create_run(
    db: Session,
    artwork_id: uuid.UUID,
    *,
    spec_id: uuid.UUID | None = None,
    rulebook_ids: list[uuid.UUID] | None = None,
) -> AnalysisRun:
    artwork = db.get(Artwork, artwork_id)
    if artwork is None:
        raise NotFoundError("Artwork not found")

    # Fall back to the latest approved spec for the artwork's product.
    if spec_id is None and artwork.product_id is not None:
        spec_id = db.scalar(
            select(ProductSpecification.id)
            .where(
                ProductSpecification.product_id == artwork.product_id,
                ProductSpecification.status == "approved",
            )
            .order_by(ProductSpecification.version.desc())
        )

    conditions = [Rule.approval_status == "approved"]
    jurisdiction = artwork.jurisdiction
    if jurisdiction:
        conditions.append(
            or_(Rule.jurisdiction == jurisdiction, Rule.jurisdiction.is_(None))
        )
    if rulebook_ids:
        conditions.append(Rule.rulebook_id.in_(rulebook_ids))
    rules = list(db.scalars(select(Rule).where(*conditions)))
    rule_ids = [r.id for r in rules]
    spec_hash = ""
    if spec_id:
        spec = db.get(ProductSpecification, spec_id)
        if spec is not None:
            spec_hash = spec.content_hash
    fingerprint = _fingerprint(artwork, spec_id, spec_hash, rules)

    existing = db.scalar(
        select(AnalysisRun).where(
            AnalysisRun.fingerprint == fingerprint,
            AnalysisRun.status.in_(
                [AnalysisStatus.QUEUED.value, AnalysisStatus.RUNNING.value,
                 AnalysisStatus.SUCCEEDED.value]
            ),
        )
    )
    if existing is not None:
        return existing

    run = AnalysisRun(
        artwork_id=artwork.id,
        product_id=artwork.product_id,
        spec_id=spec_id,
        fingerprint=fingerprint,
        inputs_snapshot={
            "artwork_id": str(artwork.id),
            "artwork_hash": artwork.content_hash,
            "spec_id": str(spec_id) if spec_id else None,
            "rule_ids": [str(r) for r in rule_ids],
            "rule_versions": {str(r.id): r.version for r in rules},
            "render_dpi": settings.render_dpi,
        },
    )
    db.add(run)
    db.commit()
    db.refresh(run)
    return run


def _session():
    from app.core.db import SessionLocal

    return SessionLocal()


def process_run(run_id: uuid.UUID) -> None:
    """Render, extract, evaluate and persist findings for one audit."""
    with _session() as db:
        run = db.get(AnalysisRun, run_id)
        if run is None:
            return

        run.status = AnalysisStatus.RUNNING.value
        run.started_at = utcnow()
        run.stage = "render"
        db.commit()

        try:
            artwork = db.get(Artwork, run.artwork_id)
            if artwork is None:
                raise NotFoundError("Artwork not found")

            data = get_storage().read(artwork.storage_key)
            if artwork.content_type == "application/pdf":
                pages = pdf_parser.render_pdf(data, dpi=settings.render_dpi)
            else:
                pages = [pdf_parser.render_image(data)]

            # Pages without a text layer are read with OCR before extraction.
            engine = ocr.get_ocr_engine()
            for page in pages:
                if page.spans:
                    continue
                result = engine.recognize(page.png)
                if result.is_empty:
                    continue
                pdf_parser.attach_ocr_spans(page, result.words, result.full_text)
                page.ocr_text = {
                    "engine": result.engine,
                    "mean_confidence": result.mean_confidence,
                    "words": [
                        {
                            "text": word.text,
                            "bbox": list(word.bbox),
                            "confidence": word.confidence,
                        }
                        for word in result.words
                    ],
                }

            db.execute(delete(ArtworkPage).where(ArtworkPage.artwork_id == artwork.id))
            page_rows: dict[int, ArtworkPage] = {}
            for page in pages:
                key = f"artwork/{artwork.id}/pages/{page.page_number}.png"
                get_storage().save(key, page.png)
                row = ArtworkPage(
                    artwork_id=artwork.id,
                    page_number=page.page_number,
                    width_px=page.width_px,
                    height_px=page.height_px,
                    dpi=page.dpi or None,
                    storage_key=key,
                    native_text=page.native_text,
                    ocr_text=page.ocr_text,
                )
                db.add(row)
                page_rows[page.page_number] = row
            artwork.page_count = len(pages)
            artwork.status = ArtworkStatus.PROCESSED.value
            db.flush()

            # --- extraction ---
            run.stage = "extract"
            db.commit()

            extraction = extract(pages)
            attach_visual_facts(extraction, pages)
            db.execute(
                delete(ExtractedField).where(ExtractedField.analysis_run_id == run.id)
            )
            for name, value in extraction.fields.items():
                db.add(
                    ExtractedField(
                        analysis_run_id=run.id,
                        artwork_page_id=page_rows.get(value.page_number).id
                        if page_rows.get(value.page_number)
                        else None,
                        field_name=name,
                        value=(value.value or "")[:2000] or None,
                        raw_text=(value.raw or "")[:4000] or None,
                        confidence=value.confidence,
                        bbox=value.bbox,
                        source=value.meta.get("source", "pdf_text"),
                    )
                )

            # --- rule evaluation ---
            run.stage = "rules"
            db.commit()

            # Guard: a raster or outlined file has no text to evaluate. Reporting
            # every declaration as "missing" would be confidently wrong.
            has_text = len(extraction.full_text.strip()) >= 10 or bool(extraction.nutrition)
            if not has_text:
                ocr_configured = engine.name != "none"
                db.add(
                    Finding(
                        analysis_run_id=run.id,
                        code="SYS-NO-TEXT",
                        title="Artwork has no machine-readable text",
                        description=(
                            "No text layer and no readable OCR text was found on the artwork. "
                            "Automated checks were skipped because reporting every declaration "
                            "as missing would be a false alarm."
                            if ocr_configured
                            else "No text layer was found and OCR is not configured. Automated "
                            "checks were skipped because reporting every declaration as missing "
                            "would be a false alarm."
                        ),
                        expected="A vector PDF with live text, or a clear scan for OCR.",
                        detected="No extractable text",
                        severity="high",
                        confidence=0.9,
                        status=FindingStatus.NEEDS_REVIEW.value,
                        recommended_fix=(
                            "Upload the vector artwork or a clearer scan."
                            if ocr_configured
                            else "Upload the vector artwork or enable OCR."
                        ),
                    )
                )
                run.inputs_snapshot = {
                    **run.inputs_snapshot,
                    "checks_run": 0,
                    "skipped": ["all: no machine-readable text"],
                    "findings": 1,
                }
                run.stage = "complete"
                run.verdict = Verdict.NEEDS_REVIEW.value
                run.status = AnalysisStatus.SUCCEEDED.value
                run.finished_at = utcnow()
                db.commit()
                logger.info("Run %s stopped: no machine-readable text", run.id)
                return

            spec_data: dict = {}
            if run.spec_id:
                spec = db.get(ProductSpecification, run.spec_id)
                if spec is not None:
                    spec_data = spec.data or {}

            comparison_rows = [asdict(row) for row in compare(extraction, spec_data)]

            rule_ids = [uuid.UUID(rid) for rid in run.inputs_snapshot.get("rule_ids", [])]
            rules = list(db.scalars(select(Rule).where(Rule.id.in_(rule_ids)))) if rule_ids else []
            result = evaluate(extraction, spec_data, rules)

            rules_by_code = {rule.code: rule for rule in rules}

            # OCR text is noisier than a native text layer. Any text-derived
            # finding from an OCR page is routed to review, never confirmed.
            ocr_pages = [page.page_number for page in pages if page.is_ocr]
            if ocr_pages:
                visual_only = {"logo_present", "colour_match", "dieline_artwork", "upc_check"}
                for draft in result.findings:
                    rule = rules_by_code.get(draft.code)
                    validator = (rule.params or {}).get("validator") if rule else None
                    if validator in visual_only:
                        continue
                    if draft.status == FindingStatus.OPEN.value:
                        draft.status = FindingStatus.NEEDS_REVIEW.value
                        draft.confidence = min(draft.confidence, 0.6)
                        draft.description = (
                            draft.description.rstrip()
                            + " Read from OCR; confirm against the artwork."
                        )

            db.execute(delete(Finding).where(Finding.analysis_run_id == run.id))

            for draft in result.findings:
                rule = rules_by_code.get(draft.code)
                finding = Finding(
                    analysis_run_id=run.id,
                    rule_id=rule.id if rule else None,
                    code=draft.code,
                    title=draft.title,
                    description=draft.description[:4000],
                    expected=(draft.expected or "")[:2000] or None,
                    detected=(draft.detected or "")[:2000] or None,
                    severity=draft.severity,
                    confidence=draft.confidence,
                    status=draft.status,
                    recommended_fix=(draft.recommended_fix or "")[:2000] or None,
                )
                db.add(finding)
                db.flush()
                for evidence in draft.evidence:
                    page_row = page_rows.get(evidence.page_number or 0)
                    db.add(
                        Evidence(
                            finding_id=finding.id,
                            artwork_page_id=page_row.id if page_row else None,
                            bbox=evidence.bbox,
                            snippet=(evidence.snippet or "")[:2000] or None,
                            source_ref=(
                                f"{rule.source_document} {rule.source_page or ''}".strip()
                                if rule
                                else None
                            ),
                        )
                    )

            # --- verdict ---
            if not rules:
                verdict = Verdict.NOT_APPLICABLE.value
            elif any(d.status == FindingStatus.OPEN.value for d in result.findings):
                verdict = Verdict.FAIL.value
            elif any(d.status == FindingStatus.NEEDS_REVIEW.value for d in result.findings):
                verdict = Verdict.NEEDS_REVIEW.value
            else:
                verdict = Verdict.PASS.value

            run.inputs_snapshot = {
                **run.inputs_snapshot,
                "checks_run": result.checks_run,
                "skipped": result.skipped,
                "findings": len(result.findings),
                "ocr_pages": ocr_pages,
                "comparison": comparison_rows,
            }
            run.stage = "complete"
            run.verdict = verdict
            run.status = AnalysisStatus.SUCCEEDED.value
            run.finished_at = utcnow()
            db.commit()
            logger.info(
                "Run %s complete: %d checks, %d findings, verdict %s",
                run.id, result.checks_run, len(result.findings), verdict,
            )

        except Exception as exc:
            db.rollback()
            failed = db.get(AnalysisRun, run_id)
            if failed is not None:
                failed.status = AnalysisStatus.FAILED.value
                failed.error = str(exc)[:4000]
                failed.finished_at = utcnow()
                db.commit()
            logger.exception("Analysis run %s failed", run_id)
