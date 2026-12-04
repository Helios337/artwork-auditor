"""Grounded follow-up questions about a finished audit.

With an LLM configured, answers are generated from the run's checks and findings.
Without one, a deterministic retrieval fallback answers from the same data, so
the feature works offline and never invents a finding.

The assistant can answer about checks that passed as well as findings.
"""

from __future__ import annotations

import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.extraction.llm_service import get_llm
from app.models.analysis import AnalysisRun, ExtractedField
from app.models.chat import ChatMessage
from app.models.finding import Finding
from app.services import check_service

STOPWORDS = {
    "the", "a", "an", "is", "are", "was", "why", "what", "how", "does", "do",
    "this", "that", "it", "for", "on", "in", "to", "of", "and", "or", "did",
    "you", "flag", "flagged", "finding", "issue", "about", "tell", "me", "valid",
}


def _tokens(text: str) -> set[str]:
    return {
        word
        for word in re.findall(r"[a-z0-9]{3,}", text.lower())
        if word not in STOPWORDS
    }


def _score(parts: list[str | None], question_tokens: set[str]) -> int:
    haystack = " ".join(part for part in parts if part).lower()
    return sum(1 for token in question_tokens if token in haystack)


def _citation(check: dict, finding: Finding | None) -> dict:
    return {
        "finding_id": str(finding.id) if finding else None,
        "code": check["code"],
        "title": (finding.title if finding else check["requirement"]),
        "status": check["status"],
        "severity": check["severity"],
        "confidence": finding.confidence if finding else None,
        "source": f"{check['source_document']} {check['source_page'] or ''}".strip(),
    }


def _answer_check(
    check: dict,
    finding: Finding | None,
    field_values: dict[str, str],
) -> str:
    if check["status"] == "pass":
        detail = ""
        if check["code"] == "FPLA-UPC-001" and field_values.get("barcode"):
            detail = (
                f" The barcode decoded as {field_values['barcode']} and the check digit "
                "is valid."
            )
        return f"PASS - {check['code']}: {check['requirement']} This check passed.{detail}"

    if check["status"] == "not_applicable":
        return f"NOT APPLICABLE - {check['code']}: {check['requirement']}"

    if finding is None:
        return f"{check['status'].upper()} - {check['code']}: {check['requirement']}"

    return (
        f"{finding.code} ({finding.severity}, {finding.status.replace('_', ' ')}): "
        f"{finding.title}. {finding.description} "
        f"Expected: {finding.expected or 'n/a'}. Detected: {finding.detected or 'n/a'}. "
        f"Confidence {finding.confidence:.2f}. "
        f"Source: {check['source_document']} {check['source_page'] or ''}."
    )


def _deterministic_answer(
    question: str,
    checks: list[dict],
    findings_by_id: dict[str, Finding],
    field_values: dict[str, str],
) -> tuple[str, list[dict]]:
    if not checks:
        return (
            "This audit has no checks recorded. Either no rules were applicable to "
            "this run, or the artwork had no machine-readable text.",
            [],
        )

    question_tokens = _tokens(question)
    lowered = question.lower()
    wants_pass = any(
        word in lowered for word in ("pass", "passed", "correct", "ok", "fine", "good")
    )
    wants_problem = any(
        word in lowered for word in ("fail", "failed", "wrong", "issue", "problem", "flag", "error")
    )

    pool = checks
    if wants_pass and not wants_problem:
        pool = [check for check in checks if check["status"] == "pass"]
    elif wants_problem and not wants_pass:
        pool = [check for check in checks if check["status"] != "pass"]
    if not pool:
        pool = checks

    explicit = next(
        (check for check in pool if check["code"].lower() in question.lower()), None
    )
    if explicit is not None:
        selected = [explicit]
    else:
        ranked = sorted(
            pool,
            key=lambda check: _score(
                [check["code"], check["requirement"], check["category"]], question_tokens
            ),
            reverse=True,
        )
        selected = [
            check
            for check in ranked
            if _score(
                [check["code"], check["requirement"], check["category"]], question_tokens
            )
            > 0
        ][:3]

    if not selected:
        if wants_pass and not wants_problem:
            selected = pool[:5]
        else:
            selected = pool[:2]

    parts = []
    citations = []
    for check in selected:
        finding = findings_by_id.get(str(check["finding_id"])) if check["finding_id"] else None
        parts.append(_answer_check(check, finding, field_values))
        citations.append(_citation(check, finding))
    return "\n\n".join(parts), citations


def ask(db: Session, run: AnalysisRun, question: str) -> tuple[str, list[dict], str, str | None]:
    checks = check_service.build_checks(db, run)
    findings = list(db.scalars(select(Finding).where(Finding.analysis_run_id == run.id)))
    findings_by_id = {str(finding.id): finding for finding in findings}
    fields = list(
        db.scalars(select(ExtractedField).where(ExtractedField.analysis_run_id == run.id))
    )
    field_values = {field.field_name: field.value or "" for field in fields}

    db.add(ChatMessage(analysis_run_id=run.id, role="user", content=question[:8000]))

    answer: str | None = None
    citations: list[dict] = []
    provider = "deterministic"
    model: str | None = None

    llm = get_llm()
    if llm.available:
        summary = check_service.summarise(checks)
        lines = []
        for check in checks:
            finding = (
                findings_by_id.get(str(check["finding_id"])) if check["finding_id"] else None
            )
            line = (
                f"- {check['code']} [{check['status']}, {check['severity']}] "
                f"{check['requirement']}"
            )
            if finding is not None:
                line += (
                    f" Expected: {finding.expected or 'n/a'}."
                    f" Detected: {finding.detected or 'n/a'}."
                    f" {finding.title}."
                )
            lines.append(line)
        context = "\n".join(lines)

        fact_keys = {
            "net_quantity",
            "net_qualifier",
            "net_dual_unit",
            "barcode",
            "serving_size",
            "servings_per_container",
            "allergens",
            "claims",
            "dominant_colours",
            "manufacturer",
            "address",
        }
        facts = "\n".join(
            f"- {key}: {value}"
            for key, value in field_values.items()
            if value and key in fact_keys
        )

        system = (
            "You answer questions about one packaging artwork audit. Use only the "
            "checks and facts provided. Cite check codes. A check with status 'pass' "
            "passed; never describe a passing check as a failure. If the provided "
            "data does not contain the answer, say so. Never invent a rule or a "
            "legal requirement."
        )
        answer = llm.complete(
            system,
            f"Verdict: {run.verdict}. Summary: {summary}.\n"
            f"Checks:\n{context}\n\nFacts read from the artwork:\n{facts}\n\n"
            f"Question: {question}",
        )
        if answer:
            provider = "llm"
            model = llm.model
            # Cite only the codes the answer actually mentions.
            checks_by_code = {check["code"]: check for check in checks}
            mentioned = []
            for code in re.findall(r"\b[A-Z]{2,}(?:-[A-Z0-9]+)+\b", answer):
                if code in checks_by_code and code not in mentioned:
                    mentioned.append(code)
            if not mentioned:
                mentioned = [c["code"] for c in checks if c["status"] != "pass"][:3]
            citations = [
                _citation(
                    checks_by_code[code],
                    findings_by_id.get(str(checks_by_code[code]["finding_id"])),
                )
                for code in mentioned
            ]

    if not answer:
        answer, citations = _deterministic_answer(
            question, checks, findings_by_id, field_values
        )

    db.add(
        ChatMessage(
            analysis_run_id=run.id,
            role="assistant",
            content=answer[:8000],
            citations=citations,
        )
    )
    db.commit()
    return answer, citations, provider, model
