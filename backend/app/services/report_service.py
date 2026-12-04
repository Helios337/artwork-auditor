"""Generate a PDF audit report: summary, comparison, findings and evidence."""

from __future__ import annotations

import hashlib
import io
import logging
import uuid
from datetime import datetime

import pymupdf
from PIL import Image
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.core.storage import Storage
from app.models.analysis import AnalysisRun
from app.models.artwork import Artwork, ArtworkPage
from app.models.finding import Evidence, Finding
from app.models.report import Report

logger = logging.getLogger(__name__)

PAGE_W, PAGE_H = 595.0, 842.0
MARGIN = 48.0
CONTENT_W = PAGE_W - 2 * MARGIN

RED = (0.75, 0.12, 0.12)
AMBER = (0.72, 0.5, 0.02)
GREEN = (0.05, 0.45, 0.2)
SLATE = (0.25, 0.3, 0.38)


class _Builder:
    def __init__(self) -> None:
        self.doc = pymupdf.open()
        self.page = None
        self.y = MARGIN
        self._new_page()

    def _new_page(self) -> None:
        self.page = self.doc.new_page(width=PAGE_W, height=PAGE_H)
        self.y = MARGIN

    def ensure(self, needed: float) -> None:
        if self.y + needed > PAGE_H - MARGIN:
            self._new_page()

    def title(self, text: str) -> None:
        self.ensure(30)
        self.page.insert_text((MARGIN, self.y), text, fontsize=18, fontname="hebo")
        self.y += 28

    def heading(self, text: str, size: float = 12) -> None:
        self.ensure(size + 12)
        self.page.insert_text((MARGIN, self.y), text, fontsize=size, fontname="hebo")
        self.y += size + 10

    def line(self, text: str, size: float = 9.5, colour=SLATE) -> None:
        self.ensure(size + 5)
        self.page.insert_text((MARGIN, self.y), text, fontsize=size, fontname="helv", color=colour)
        self.y += size + 4

    def paragraph(self, text: str, size: float = 9, colour=SLATE, indent: float = 0) -> None:
        width = CONTENT_W - indent
        for line in _wrap(text, size, width):
            self.ensure(size + 4)
            self.page.insert_text(
                (MARGIN + indent, self.y), line, fontsize=size, fontname="helv", color=colour
            )
            self.y += size + 3
        self.y += 3

    def table_row(self, cells: list[tuple[str, float]], size: float = 8.5) -> None:
        self.ensure(size + 8)
        x = MARGIN
        for text, width in cells:
            self.page.insert_text((x, self.y), text, fontsize=size, fontname="helv", color=SLATE)
            x += width
        self.y += size + 5

    def badge(self, text: str, colour) -> None:
        self.ensure(22)
        width = pymupdf.get_text_length(text, fontname="hebo", fontsize=10) + 16
        rect = pymupdf.Rect(MARGIN, self.y - 10, MARGIN + width, self.y + 6)
        self.page.draw_rect(rect, color=colour, fill=None, width=1.2)
        self.page.insert_text(
            (MARGIN + 8, self.y), text, fontsize=10, fontname="hebo", color=colour
        )
        self.y += 18

    def save(self) -> bytes:
        data = self.doc.tobytes()
        self.doc.close()
        return data


def _wrap(text: str, size: float, width: float) -> list[str]:
    words = text.split()
    lines: list[str] = []
    current = ""
    for word in words:
        trial = f"{current} {word}".strip()
        if pymupdf.get_text_length(trial, fontname="helv", fontsize=size) <= width:
            current = trial
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines or [""]


def _prepare_image(data: bytes, max_edge: int = 1600) -> bytes:
    """Downscale and recompress page renders so the report stays small."""
    with Image.open(io.BytesIO(data)) as image:
        image = image.convert("RGB")
        if max(image.size) > max_edge:
            image.thumbnail((max_edge, max_edge), Image.LANCZOS)
        buffer = io.BytesIO()
        image.save(buffer, format="JPEG", quality=82)
        return buffer.getvalue()


def _status_colour(status: str):
    if status in ("fail", "accepted", "mismatch", "open"):
        return RED
    if status in ("needs_review", "missing", "not_linked"):
        return AMBER
    if status in ("pass", "match"):
        return GREEN
    return SLATE


def generate(db: Session, storage: Storage, run_id: uuid.UUID) -> Report:
    run = db.get(AnalysisRun, run_id)
    if run is None:
        raise NotFoundError("Analysis run not found")

    artwork = db.get(Artwork, run.artwork_id)
    pages = list(
        db.scalars(
            select(ArtworkPage)
            .where(ArtworkPage.artwork_id == run.artwork_id)
            .order_by(ArtworkPage.page_number)
        )
    )
    findings = list(
        db.scalars(
            select(Finding)
            .where(Finding.analysis_run_id == run_id)
            .order_by(Finding.severity.desc())
        )
    )
    counts = {"open": 0, "needs_review": 0, "accepted": 0, "rejected": 0, "modified": 0}
    for finding in findings:
        counts[finding.status] = counts.get(finding.status, 0) + 1

    rows = run.inputs_snapshot.get("comparison") or []
    matched = sum(1 for row in rows if row.get("status") == "match")
    mismatched = sum(1 for row in rows if row.get("status") == "mismatch")
    missing = sum(1 for row in rows if row.get("status") == "missing")

    builder = _Builder()
    builder.title("Packaging Artwork Audit Report")
    builder.line(f"File: {artwork.filename if artwork else 'unknown'}")
    builder.line(f"Run: {run.id}")
    builder.line(f"Generated: {datetime.now().strftime('%d %b %Y, %H:%M')}")
    builder.y += 4
    builder.badge((run.verdict or "pending").upper(), _status_colour(run.verdict or ""))
    builder.y += 6

    builder.heading("Summary")
    builder.line(
        f"{len(findings)} findings: {counts.get('open', 0)} confirmed, "
        f"{counts.get('needs_review', 0)} need review, "
        f"{counts.get('accepted', 0)} accepted, {counts.get('rejected', 0)} rejected."
    )
    builder.line(
        f"Specification comparison: {matched} matched, {mismatched} mismatched, {missing} missing."
    )
    builder.line("Decision support only. Every FAIL and NEEDS_REVIEW requires a human reviewer.")

    builder.heading("Specification comparison")
    if not rows:
        builder.paragraph("No specification comparison was available for this run.")
    else:
        builder.table_row(
            [("Field", 150), ("Approved", 150), ("Printed", 150), ("Status", 60)], size=8
        )
        for row in rows:
            expected = (row.get("expected") or "-")[:38]
            detected = (row.get("detected") or "-")[:38]
            builder.table_row(
                [
                    ((row.get("label") or "")[:28], 150),
                    (expected, 150),
                    (detected, 150),
                    ((row.get("status") or "").upper(), 60),
                ]
            )
            if row.get("note"):
                builder.paragraph(row["note"], size=8, indent=8)

    builder.heading("Findings")
    if not findings:
        builder.paragraph(
            "No findings. Either the artwork passed every approved rule or no rules applied."
        )
    for finding in findings:
        builder.ensure(60)
        builder.line(
            f"{finding.severity.upper()}  |  {finding.code}  |  {finding.status.upper()}  |  "
            f"confidence {finding.confidence:.2f}",
            size=8.5,
            colour=_status_colour(finding.status),
        )
        builder.line(finding.title, size=10)
        builder.paragraph(finding.description, size=8.5)
        if finding.expected:
            builder.paragraph(f"Expected: {finding.expected}", size=8, indent=8)
        if finding.detected:
            builder.paragraph(f"Detected: {finding.detected}", size=8, indent=8)
        if finding.recommended_fix:
            builder.paragraph(f"Fix: {finding.recommended_fix}", size=8, indent=8)
        builder.y += 6

    # Evidence pages
    if pages:
        evidence = list(
            db.scalars(
                select(Evidence).where(
                    Evidence.finding_id.in_([finding.id for finding in findings])
                )
            )
        )
        findings_by_id = {finding.id: finding for finding in findings}
        for page in pages:
            builder._new_page()
            builder.heading(f"Evidence - page {page.page_number}")
            image = _prepare_image(storage.read(page.storage_key))
            max_w, max_h = CONTENT_W, 560
            scale = min(max_w / page.width_px, max_h / page.height_px)
            w, h = page.width_px * scale, page.height_px * scale
            rect = pymupdf.Rect(MARGIN, builder.y, MARGIN + w, builder.y + h)
            builder.page.insert_image(rect, stream=image)
            for item in evidence:
                if item.artwork_page_id != page.id or not item.bbox:
                    continue
                finding = findings_by_id.get(item.finding_id)
                colour = _status_colour(finding.status if finding else "needs_review")
                box = item.bbox
                box_rect = pymupdf.Rect(
                    rect.x0 + box.get("x0", 0) * scale,
                    rect.y0 + box.get("y0", 0) * scale,
                    rect.x0 + box.get("x1", 0) * scale,
                    rect.y0 + box.get("y1", 0) * scale,
                )
                builder.page.draw_rect(box_rect, color=colour, width=1.2)
            builder.y = rect.y1 + 12
            builder.line(
                "Red = confirmed, amber = needs review. "
                "Decision support only; a human must approve before launch.",
                size=8,
            )

    data = builder.save()
    key = f"reports/{run.id}/{uuid.uuid4()}.pdf"
    storage.save(key, data)
    report = Report(
        analysis_run_id=run.id,
        format="pdf",
        storage_key=key,
        content_hash=hashlib.sha256(data).hexdigest(),
    )
    db.add(report)
    db.commit()
    db.refresh(report)
    logger.info("Generated report %s for run %s (%d bytes)", report.id, run.id, len(data))
    return report


def latest(db: Session, run_id: uuid.UUID) -> Report | None:
    return db.scalar(
        select(Report)
        .where(Report.analysis_run_id == run_id)
        .order_by(Report.created_at.desc())
    )
