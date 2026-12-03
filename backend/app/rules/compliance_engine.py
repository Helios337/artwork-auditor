"""Compliance engine: run approved rules against an extraction."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

from app.extraction.field_extractor import Extraction
from app.rules.validators import REGISTRY, FindingDraft, RuleSpec

logger = logging.getLogger(__name__)


@dataclass
class EvaluationResult:
    findings: list[FindingDraft]
    checks_run: int
    skipped: list[str]


def evaluate(
    extraction: Extraction,
    spec: dict[str, Any] | None,
    rules: list[Any],
) -> EvaluationResult:
    """Run every approved rule whose validator is registered.

    `rules` are ORM objects; only their code, severity, params and requirement
    are read, so the engine stays independent of persistence.
    """
    spec = spec or {}
    findings: list[FindingDraft] = []
    skipped: list[str] = []
    checks = 0

    for rule in rules:
        params = rule.params or {}
        validator_name = params.get("validator")
        validator = REGISTRY.get(validator_name)
        if validator is None:
            skipped.append(f"{rule.code}: unknown validator '{validator_name}'")
            continue

        rule_spec = RuleSpec(
            code=rule.code,
            severity=rule.severity,
            params=params,
            requirement=rule.requirement,
        )
        checks += 1
        try:
            findings.extend(validator(rule_spec, extraction, spec))
        except Exception:
            logger.exception("Validator %s failed for rule %s", validator_name, rule.code)
            skipped.append(f"{rule.code}: validator error")

    return EvaluationResult(findings=findings, checks_run=checks, skipped=skipped)
