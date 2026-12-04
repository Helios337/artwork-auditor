"""Build the per-rule check list for a run: pass, fail, review, not applicable."""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.analysis import AnalysisRun
from app.models.finding import Finding
from app.models.rulebook import Rule


def build_checks(db: Session, run: AnalysisRun) -> list[dict]:
    rule_ids = [uuid.UUID(rid) for rid in run.inputs_snapshot.get("rule_ids", [])]
    rules = list(db.scalars(select(Rule).where(Rule.id.in_(rule_ids)))) if rule_ids else []
    findings = list(db.scalars(select(Finding).where(Finding.analysis_run_id == run.id)))

    by_code: dict[str, list[Finding]] = {}
    for finding in findings:
        by_code.setdefault(finding.code, []).append(finding)

    skipped = {
        entry.split(":")[0].strip()
        for entry in run.inputs_snapshot.get("skipped", [])
        if isinstance(entry, str)
    }

    checks: list[dict] = []
    for rule in rules:
        related = by_code.get(rule.code, [])
        if rule.code in skipped:
            status, finding_id = "not_applicable", None
        elif any(f.status in ("open", "accepted") for f in related):
            status = "fail"
            finding_id = next(f.id for f in related if f.status in ("open", "accepted"))
        elif any(f.status == "needs_review" for f in related):
            status = "needs_review"
            finding_id = next(f.id for f in related if f.status == "needs_review")
        else:
            status, finding_id = "pass", None

        checks.append(
            {
                "rule_id": str(rule.id),
                "code": rule.code,
                "requirement": rule.requirement,
                "category": rule.category,
                "severity": rule.severity,
                "status": status,
                "finding_id": finding_id,
                "source_document": rule.source_document,
                "source_page": rule.source_page,
            }
        )
    return checks


def summarise(checks: list[dict]) -> dict[str, int]:
    summary = {"pass": 0, "fail": 0, "needs_review": 0, "not_applicable": 0}
    for check in checks:
        summary[check["status"]] += 1
    return summary
