"""Turn a rulebook document (PDF or DOCX) into draft rules.

Two paths:
1. Deterministic: the document uses the `RULE <CODE>` block convention below.
   This is the reliable path and needs no model.
2. LLM-assisted: free-form documents are sent to the configured LLM, which
   proposes draft rules. They always land as drafts and need human approval.

Block convention (readable in Word and in a PDF):

    RULE BRAND-LOGO-001
    category: brand
    severity: high
    validator: logo_present
    params: {"logo": "primary_logo", "min_width_mm": 20}
    requirement: The primary brand logo must appear on the front panel.
    source: Brand Guidelines v2
    page: Section 3
"""

from __future__ import annotations

import io
import json
import logging
import re
from typing import Any

import pymupdf

logger = logging.getLogger(__name__)

RULE_HEADER = re.compile(r"^\s*(?:RULE\s+|#{1,6}\s*)([A-Z][A-Z0-9]*(?:-[A-Z0-9]+)+)\s*$")
KEY_VALUE = re.compile(r"^\s*([a-z_]+)\s*:\s*(.+?)\s*$")

KNOWN_KEYS = {
    "category",
    "severity",
    "validator",
    "params",
    "requirement",
    "source",
    "page",
    "section",
    "jurisdiction",
    "product_category",
    "validation_method",
}


def extract_text(data: bytes, content_type: str) -> str:
    if content_type == "application/pdf":
        with pymupdf.open(stream=data, filetype="pdf") as doc:
            return "\n".join(page.get_text("text") for page in doc)
    if "wordprocessingml" in content_type:
        import docx

        document = docx.Document(io.BytesIO(data))
        parts = [p.text for p in document.paragraphs]
        for table in document.tables:
            for row in table.rows:
                parts.append(" | ".join(cell.text for cell in row.cells))
        return "\n".join(parts)
    raise ValueError(f"Unsupported rulebook type: {content_type}")


def parse_rules(text: str) -> list[dict[str, Any]]:
    rules: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None

    for line in text.splitlines():
        header = RULE_HEADER.match(line)
        if header:
            if current:
                rules.append(current)
            current = {"code": header.group(1)}
            continue
        if current is None:
            continue
        match = KEY_VALUE.match(line)
        if not match:
            continue
        key, value = match.group(1), match.group(2)
        if key not in KNOWN_KEYS:
            continue
        if key == "params":
            try:
                current["params"] = json.loads(value)
            except json.JSONDecodeError:
                logger.warning("Bad params JSON for %s: %s", current.get("code"), value)
                current["params"] = {}
        else:
            current[key] = value

    if current:
        rules.append(current)

    return [rule for rule in rules if rule.get("requirement") and rule.get("validator")]


def _normalise(rule: dict[str, Any], jurisdiction: str, category: str) -> dict[str, Any]:
    params = dict(rule.get("params") or {})
    if rule.get("validator"):
        params["validator"] = rule["validator"]
    return {
        "code": rule["code"],
        "category": rule.get("category", "general"),
        "requirement": rule["requirement"],
        "source_document": rule.get("source", "Uploaded rulebook"),
        "source_page": rule.get("page") or rule.get("section"),
        "source_section": rule.get("section"),
        "jurisdiction": rule.get("jurisdiction", jurisdiction),
        "product_category": rule.get("product_category", category),
        "severity": rule.get("severity", "medium"),
        "validation_method": rule.get("validation_method", "deterministic"),
        "params": params,
    }


def ingest(
    data: bytes,
    content_type: str,
    *,
    jurisdiction: str,
    product_category: str | None,
) -> tuple[list[dict[str, Any]], str]:
    """Return (rules, method). method is 'structured', 'llm' or 'none'."""
    text = extract_text(data, content_type)
    parsed = parse_rules(text)
    if parsed:
        return [
            _normalise(rule, jurisdiction, product_category or "")
            for rule in parsed
        ], "structured"

    from app.extraction.llm_service import get_llm

    proposed = get_llm().propose_rules(text)
    if proposed:
        normalised = []
        for rule in proposed:
            if not rule.get("requirement"):
                continue
            normalised.append(_normalise(rule, jurisdiction, product_category or ""))
        return [r for r in normalised if r["params"].get("validator")], "llm"

    return [], "none"
