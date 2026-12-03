import io

import docx
import pymupdf

from app.core.validation import DOCX_TYPE
from app.ingestion.rulebook_doc import extract_text, parse_rules

BLOCK = """RULE BRAND-001
category: brand
severity: high
validator: logo_present
params: {"logo": "primary_logo", "min_width_mm": 20}
requirement: The primary logo must appear on the front panel.
source: Brand Guidelines v2
page: Section 3
"""


def test_parse_rule_blocks():
    rules = parse_rules(BLOCK)
    assert len(rules) == 1
    rule = rules[0]
    assert rule["code"] == "BRAND-001"
    assert rule["validator"] == "logo_present"
    assert rule["params"] == {"logo": "primary_logo", "min_width_mm": 20}
    assert rule["severity"] == "high"


def test_parse_multiple_blocks_and_ignore_prose():
    text = (
        "Intro paragraph that is not a rule.\n\n"
        + BLOCK
        + "\n"
        + BLOCK.replace("BRAND-001", "BRAND-002")
    )
    rules = parse_rules(text)
    assert [rule["code"] for rule in rules] == ["BRAND-001", "BRAND-002"]


def test_parse_skips_blocks_without_validator():
    text = "RULE X-001\ncategory: x\nrequirement: something\n"
    assert parse_rules(text) == []


def test_extract_text_from_docx():
    document = docx.Document()
    for line in BLOCK.splitlines():
        document.add_paragraph(line)
    buffer = io.BytesIO()
    document.save(buffer)

    text = extract_text(buffer.getvalue(), DOCX_TYPE)
    assert "RULE BRAND-001" in text
    assert parse_rules(text)[0]["code"] == "BRAND-001"


def test_extract_text_from_pdf():
    doc = pymupdf.open()
    page = doc.new_page()
    y = 72
    for line in BLOCK.splitlines():
        page.insert_text((72, y), line, fontsize=8)
        y += 12
    data = doc.tobytes()
    doc.close()

    text = extract_text(data, "application/pdf")
    assert "RULE BRAND-001" in text
    assert parse_rules(text)[0]["code"] == "BRAND-001"
