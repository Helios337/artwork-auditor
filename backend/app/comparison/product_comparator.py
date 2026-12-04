"""Compare extracted artwork fields against the approved specification.

This is the product-specification comparison step. It is separate from rule
evaluation: rules decide pass/fail, comparison answers "does what is printed
match what was approved", field by field, with a readable delta.
"""

# ruff: noqa: E501

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from app.extraction.field_extractor import Extraction, Field

MATCH = "match"
MISMATCH = "mismatch"
MISSING = "missing"
NOT_LINKED = "not_linked"

STOPWORDS = {
    "and", "or", "in", "of", "with", "the", "a", "an", "varying", "proportions",
    "natural", "flavoring", "flavouring", "ingredients", "contains", "may",
    "organic", "dried", "crystallized", "pink", "himalayan", "cane",
    "allergen", "information", "declaration", "statement", "identity", "warning",
}


@dataclass
class ComparisonRow:
    field: str
    label: str
    expected: str | None
    detected: str | None
    status: str
    note: str | None = None


def _value(extraction: Extraction, name: str) -> str | None:
    aliases = {"product_name": "statement_of_identity"}
    field: Field | None = extraction.fields.get(name) or extraction.fields.get(
        aliases.get(name, "")
    )
    return field.value if field and field.value else None


def _tokens(text: str | None) -> set[str]:
    if not text:
        return set()
    text = re.sub(r"\([^)]*\)", " ", text.lower())
    text = re.sub(r"\d+(?:\.\d+)?\s*%", " ", text)
    words = re.findall(r"[a-z][a-z\-]+", text)
    result = set()
    for word in words:
        if word in STOPWORDS or len(word) <= 2:
            continue
        if word.endswith("ies") and len(word) > 4:
            word = word[:-3] + "y"
        elif word.endswith("s") and len(word) > 3:
            word = word[:-1]
        result.add(word)
    return result


def _quantity(text: str | None) -> tuple[float, str] | None:
    if not text:
        return None
    match = re.search(r"(\d+(?:\.\d+)?)\s*(kg|g|mg|oz|lb|ml|l)\b", text, re.I)
    return (float(match.group(1)), match.group(2).lower()) if match else None


def _num(value: Any) -> float | None:
    if isinstance(value, dict):
        value = value.get("value")
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        match = re.search(r"\d+(?:\.\d+)?", value)
        return float(match.group(0)) if match else None
    return None


def compare(extraction: Extraction, spec: dict[str, Any] | None) -> list[ComparisonRow]:
    spec = spec or {}
    if not spec:
        return [
            ComparisonRow(
                field="specification",
                label="Product specification",
                expected="An approved specification linked to this artwork",
                detected="Not linked",
                status=NOT_LINKED,
                note="Link the artwork to a product with an approved specification to enable comparison.",
            )
        ]

    rows: list[ComparisonRow] = []

    # Net quantity
    approved_qty = _quantity(spec.get("net_quantity"))
    printed_qty = _quantity(_value(extraction, "net_quantity"))
    if approved_qty and printed_qty:
        same = abs(approved_qty[0] - printed_qty[0]) < 1e-6 and approved_qty[1] == printed_qty[1]
        rows.append(
            ComparisonRow(
                "net_quantity",
                "Net quantity",
                f"{approved_qty[0]:g} {approved_qty[1]}",
                f"{printed_qty[0]:g} {printed_qty[1]}",
                MATCH if same else MISMATCH,
                None if same else "Declared quantity differs from the approved quantity.",
            )
        )
    elif approved_qty and not printed_qty:
        rows.append(
            ComparisonRow(
                "net_quantity", "Net quantity", f"{approved_qty[0]:g} {approved_qty[1]}", None, MISSING
            )
        )

    # Product name and brand
    full_text = extraction.full_text.lower()
    for key, label in (("product_name", "Product name"), ("brand", "Brand")):
        expected = spec.get(key)
        detected = _value(extraction, key)
        if not expected:
            continue
        if not detected:
            want = _tokens(expected)
            if want and want <= _tokens(full_text):
                rows.append(
                    ComparisonRow(
                        key, label, expected, "present in the printed copy", MATCH
                    )
                )
            else:
                rows.append(
                    ComparisonRow(key, label, expected, None, MISSING, "Not found in the printed copy.")
                )
            continue
        want = _tokens(expected)
        got = _tokens(detected)
        same = want <= got or got <= want
        rows.append(
            ComparisonRow(
                key,
                label,
                expected,
                detected,
                MATCH if same else MISMATCH,
                None if same else f"Approved wording uses {', '.join(sorted(want - got)) or 'different terms'}.",
            )
        )

    # Ingredients
    approved = spec.get("ingredients")
    printed = _value(extraction, "ingredients")
    if approved:
        if not printed:
            rows.append(ComparisonRow("ingredients", "Ingredients", approved, None, MISSING))
        else:
            want = _tokens(approved)
            got = _tokens(printed)
            added = sorted(got - want)
            removed = sorted(want - got)
            if added or removed:
                parts = []
                if added:
                    parts.append("added: " + ", ".join(added))
                if removed:
                    parts.append("missing: " + ", ".join(removed))
                rows.append(
                    ComparisonRow(
                        "ingredients",
                        "Ingredients",
                        approved,
                        printed,
                        MISMATCH,
                        "; ".join(parts),
                    )
                )
            else:
                rows.append(ComparisonRow("ingredients", "Ingredients", approved, printed, MATCH))

    # Allergens
    approved_allergens = spec.get("allergens")
    printed_allergens = _value(extraction, "allergens")
    if approved_allergens:
        if not printed_allergens:
            rows.append(
                ComparisonRow("allergens", "Allergens", approved_allergens, None, MISSING)
            )
        else:
            want = _tokens(approved_allergens)
            got = _tokens(printed_allergens)
            same = want == got
            rows.append(
                ComparisonRow(
                    "allergens",
                    "Allergens",
                    approved_allergens,
                    printed_allergens,
                    MATCH if same else MISMATCH,
                    None if same else "Allergen wording differs from the approved declaration.",
                )
            )

    # Claims
    approved_claims = [c.lower() for c in spec.get("claims") or []]
    printed_claims = _value(extraction, "claims")
    if approved_claims:
        got = {c.strip().lower() for c in (printed_claims or "").split(",") if c.strip()}
        missing_claims = [c for c in approved_claims if c not in got]
        extra_claims = [c for c in got if c not in approved_claims]
        if missing_claims or extra_claims:
            parts = []
            if missing_claims:
                parts.append("missing: " + ", ".join(missing_claims))
            if extra_claims:
                parts.append("not approved: " + ", ".join(extra_claims))
            rows.append(
                ComparisonRow(
                    "claims",
                    "Marketing claims",
                    ", ".join(approved_claims),
                    printed_claims,
                    MISMATCH,
                    "; ".join(parts),
                )
            )
        else:
            rows.append(
                ComparisonRow(
                    "claims", "Marketing claims", ", ".join(approved_claims), printed_claims, MATCH
                )
            )

    # Nutrition
    approved_nutrition = spec.get("nutrition") or {}
    for key, approved in approved_nutrition.items():
        expected = _num(approved)
        if expected is None:
            continue
        printed = extraction.nutrition.get(key)
        detected = printed.amount if printed else None
        label = key.replace("_", " ").replace(" g", " (g)").replace(" mg", " (mg)").replace(" mcg", " (mcg)")
        unit = (approved.get("unit") if isinstance(approved, dict) else "") or (printed.unit if printed else "")
        if detected is None:
            rows.append(
                ComparisonRow(key, label.title(), f"{expected:g}{unit}", None, MISSING)
            )
            continue
        tolerance = max(0.1 * abs(expected), 0.1)
        same = abs(detected - expected) <= tolerance
        rows.append(
            ComparisonRow(
                key,
                label.title(),
                f"{expected:g}{unit}",
                f"{detected:g}{unit}",
                MATCH if same else MISMATCH,
                None if same else f"Differs by {abs(detected - expected):g}{unit}.",
            )
        )

    return rows


def summarise(rows: list[ComparisonRow]) -> dict[str, int]:
    summary = {MATCH: 0, MISMATCH: 0, MISSING: 0, NOT_LINKED: 0}
    for row in rows:
        summary[row.status] = summary.get(row.status, 0) + 1
    return summary
