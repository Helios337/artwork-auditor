"""End-to-end evaluation of the real Dancing Fish artwork.

This is the regression test that matters: it asserts which findings the engine
must produce, and which it must not, on a real dieline proof.
"""

from dataclasses import dataclass
from pathlib import Path

import pytest

from app.extraction.field_extractor import extract
from app.ingestion.content_sheet import parse_content_sheet
from app.rules.compliance_engine import evaluate
from app.scripts.us_rules import US_RULES
from app.vision.pdf_parser import render_pdf

REAL = Path(__file__).resolve().parents[2] / "samples" / "real"


@dataclass
class RuleStub:
    code: str
    severity: str
    params: dict
    requirement: str = ""
    content_hash: str = ""


@pytest.fixture(scope="module")
def result():
    pages = render_pdf((REAL / "dancingfish_carton.pdf").read_bytes(), dpi=200)
    extraction = extract(pages)
    spec = parse_content_sheet((REAL / "dancingfish_content_sheet.xlsx").read_bytes())
    rules = [
        RuleStub(
            code=rule["code"],
            severity=rule["severity"],
            params=rule["params"],
            requirement=rule["requirement"],
        )
        for rule in US_RULES
    ]
    return evaluate(extraction, spec, rules)


def _codes(result):
    return {finding.code for finding in result.findings}


def test_all_rules_ran(result):
    assert result.checks_run == len(US_RULES)
    assert result.skipped == []


def test_expected_findings(result):
    codes = _codes(result)
    assert "FPLA-NETQTY-001" in codes  # no "Net Wt" qualifier
    assert "FPLA-NETQTY-002" in codes  # no US customary unit
    assert "SPEC-ING-001" in codes  # walnuts, flax, pumpkin, strawberries, honey %
    assert "FDA-ALLERGEN-001" in codes  # "May Contain" for actual ingredients
    assert "FDA-NUTR-002" in codes  # serving size has no unit
    assert "FDA-NUTR-004" in codes  # %DV column inconsistent
    assert "FDA-NUTR-006" in codes  # calories vs macros
    assert "FDA-NUTR-007" in codes  # macros exceed serving size
    assert "FDA-NUTR-005" in codes  # EU panel on a US pack
    assert "FDA-CLAIM-001" in codes  # no added sugar vs honey
    assert "FDA-MFG-001" in codes  # no place of business
    assert "FDA-ART-001" in codes  # dieline proof, not final art


def test_no_false_positives(result):
    codes = _codes(result)
    assert "FPLA-NETQTY-003" not in codes  # 480g matches the spec
    assert "FPLA-NETQTY-004" not in codes  # 4.36 mm is above 1.59 mm
    assert "FDA-ING-001" not in codes  # ingredients present
    assert "FDA-NUTR-001" not in codes  # nutrition panel present
    assert "FDA-NAME-001" not in codes  # "BERRY CRUNCH" present
    assert "FDA-BRAND-001" not in codes  # "Dancing Fish" present


def test_ambiguous_findings_route_to_review(result):
    by_code = {finding.code: finding for finding in result.findings}
    assert by_code["FDA-ALLERGEN-001"].status == "needs_review"
    assert by_code["FDA-NUTR-003"].status == "needs_review"
    assert by_code["FPLA-UPC-001"].status == "needs_review"
    assert by_code["FDA-ART-001"].status == "needs_review"


def test_confirmed_findings_are_open(result):
    by_code = {finding.code: finding for finding in result.findings}
    for code in ["FPLA-NETQTY-001", "FDA-CLAIM-001", "FDA-NUTR-004", "SPEC-ING-001"]:
        assert by_code[code].status == "open"


def test_nutrition_dv_has_evidence_for_every_mismatch(result):
    finding = next(f for f in result.findings if f.code == "FDA-NUTR-004")
    assert len(finding.evidence) == 10
    assert all(box.bbox for box in finding.evidence)


def test_ingredient_finding_names_the_added_items(result):
    finding = next(f for f in result.findings if f.code == "SPEC-ING-001")
    description = finding.description.lower()
    for item in ["walnut", "flax", "pumpkin", "strawberry"]:
        assert item in description
    assert "honey" in description


def test_claim_finding_names_the_conflict(result):
    finding = next(f for f in result.findings if f.code == "FDA-CLAIM-001")
    assert "honey" in finding.detected.lower()
    assert "coconut sugar" in finding.detected.lower()
