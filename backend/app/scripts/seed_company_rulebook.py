"""Generate the internal company rulebook as DOCX and PDF.

The document uses the `RULE <CODE>` block convention so it can be ingested
deterministically. It is a demo rulebook, not legal advice.

Usage:
    python -m app.scripts.seed_company_rulebook [--upload]
"""

from __future__ import annotations

import argparse
from pathlib import Path

import docx
import pymupdf

OUT_DIR = Path(__file__).resolve().parents[3] / "samples" / "rulebooks"

TITLE = "Dancing Fish - Internal Packaging Rulebook"
INTRO = (
    "This document records how Dancing Fish interprets its regulatory obligations "
    "and brand requirements for packaging artwork. Each rule below is a draft that "
    "must be approved before it can produce findings. Rules are written in the "
    "RULE <CODE> block format so the auditor can ingest them directly."
)

RULES = [
    {
        "code": "BRAND-LOGO-001",
        "category": "brand",
        "severity": "high",
        "validator": "logo_present",
        "params": {"logo": "primary_logo", "min_width_mm": 20},
        "requirement": (
            "The primary Dancing Fish logo must appear on the front panel at least 20 mm wide."
        ),        "source": "Brand Guidelines v2",
        "page": "Section 3.1",
    },
    {
        "code": "BRAND-COLOUR-001",
        "category": "brand_colour",
        "severity": "medium",
        "validator": "colour_match",
        "params": {"hex": "#5e3991", "delta_e": 8},
        "requirement": "The brand purple #5e3991 must be used on the pack within delta-E 8.",
        "source": "Brand Guidelines v2",
        "page": "Section 3.2",
    },
    {
        "code": "REG-LOGO-001",
        "category": "regulatory_logo",
        "severity": "high",
        "validator": "logo_present",
        "params": {"logo": "usda_organic"},
        "requirement": "The USDA Organic seal must appear when organic certification is claimed.",
        "source": "Company interpretation of 7 CFR Part 205",
        "page": "Section 4",
    },
    {
        "code": "REG-LOGO-002",
        "category": "regulatory_logo",
        "severity": "high",
        "validator": "logo_present",
        "params": {"logo": "vegan_mark"},
        "requirement": "A certified vegan mark must appear when the product is described as vegan.",
        "source": "Company interpretation of vegan certification",
        "page": "Section 5",
    },
    {
        "code": "REG-LOGO-003",
        "category": "regulatory_logo",
        "severity": "medium",
        "validator": "logo_present",
        "params": {"logo": "recycling_mark"},
        "requirement": "A recycling mark must appear on the carton.",
        "source": "Company sustainability policy",
        "page": "Section 6",
    },
    {
        "code": "TYPO-001",
        "category": "typography",
        "severity": "high",
        "validator": "font_min_mm",
        "params": {"field": "net_quantity", "min_height_mm": 1.59, "label": "Net quantity"},
        "requirement": "Net quantity type must be at least 1.59 mm high.",
        "source": "Company interpretation of 21 CFR 101.105",
        "page": "Section 7.1",
    },
    {
        "code": "TYPO-002",
        "category": "typography",
        "severity": "medium",
        "validator": "font_min_mm",
        "params": {"field": "ingredients", "min_height_mm": 1.0, "label": "Ingredient list"},
        "requirement": "Ingredient list type must be at least 1.0 mm high.",
        "source": "Company readability standard",
        "page": "Section 7.2",
    },
    {
        "code": "TYPO-003",
        "category": "typography",
        "severity": "medium",
        "validator": "font_min_mm",
        "params": {"field": "allergens", "min_height_mm": 1.0, "label": "Allergen statement"},
        "requirement": "Allergen statement type must be at least 1.0 mm high.",
        "source": "Company readability standard",
        "page": "Section 7.3",
    },
    {
        "code": "MKT-001",
        "category": "marketing_copy",
        "severity": "high",
        "validator": "claim_conflict",
        "params": {
            "claim": "no added sugar",
            "conflict_terms": ["honey", "coconut sugar", "cane sugar"],
        },
        "requirement": "A 'no added sugar' claim must not conflict with added-sugar ingredients.",
        "source": "Company interpretation of 21 CFR 101.60",
        "page": "Section 8.1",
    },
    {
        "code": "MKT-002",
        "category": "marketing_copy",
        "severity": "high",
        "validator": "claim_requires_logo",
        "params": {"claim": "organic", "logo": "usda_organic"},
        "requirement": "An organic claim requires the USDA Organic seal on the pack.",
        "source": "Company interpretation of 7 CFR Part 205",
        "page": "Section 8.2",
    },
    {
        "code": "MKT-003",
        "category": "marketing_copy",
        "severity": "medium",
        "validator": "prohibited_terms",
        "params": {"terms": ["healthy", "cures", "guaranteed", "clinically proven"]},
        "requirement": "Prohibited marketing terms must not appear on the pack.",
        "source": "Company marketing standards",
        "page": "Section 8.3",
    },
]


def _block_lines(rule: dict) -> list[str]:
    import json

    return [
        f"RULE {rule['code']}",
        f"category: {rule['category']}",
        f"severity: {rule['severity']}",
        f"validator: {rule['validator']}",
        f"params: {json.dumps(rule['params'])}",
        f"requirement: {rule['requirement']}",
        f"source: {rule['source']}",
        f"page: {rule['page']}",
        "",
    ]


def write_docx() -> Path:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    document = docx.Document()
    document.add_heading(TITLE, level=1)
    document.add_paragraph(INTRO)
    for rule in RULES:
        for line in _block_lines(rule):
            document.add_paragraph(line)
    path = OUT_DIR / "company_rulebook.docx"
    document.save(path)
    return path


def write_pdf() -> Path:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    page.insert_text((56, 64), TITLE, fontsize=14)
    y = 90
    for line in INTRO.split(". "):
        if not line.strip():
            continue
        page.insert_text((56, y), line.strip()[:95], fontsize=8)
        y += 12
    y += 10
    for rule in RULES:
        for line in _block_lines(rule):
            if y > 800:
                page = doc.new_page(width=595, height=842)
                y = 64
            page.insert_text((56, y), line[:110], fontsize=7)
            y += 11
    path = OUT_DIR / "company_rulebook.pdf"
    doc.save(path)
    doc.close()
    return path


def upload(path: Path, api: str) -> None:
    import httpx

    with path.open("rb") as handle:
        response = httpx.post(
            f"{api}/api/rulebooks/upload",
            files={"file": (path.name, handle)},
            data={
                "title": TITLE,
                "jurisdiction": "US",
                "product_category": "food",
            },
            timeout=60,
        )
    response.raise_for_status()
    body = response.json()
    print(
        f"uploaded {path.name}: {body['rule_count']} rules "
        f"({body.get('extraction_method')}), status {body['status']}, id {body['id']}"
    )


def upload_local(path: Path) -> None:
    """Create and approve the rulebook directly in the database, no API needed."""
    from sqlalchemy import select

    from app.core.db import SessionLocal
    from app.core.storage import get_storage
    from app.models.rulebook import Rulebook
    from app.schemas.rulebook import RulebookUploadMeta
    from app.services import rulebook_service

    data = path.read_bytes()
    with SessionLocal() as db:
        existing = db.scalar(select(Rulebook).where(Rulebook.title == TITLE))
        if existing is not None:
            print(f"rulebook already exists: {existing.id}")
            return
        rulebook = rulebook_service.create_rulebook(
            db,
            get_storage(),
            data=data,
            filename=path.name,
            meta=RulebookUploadMeta(
                title=TITLE, jurisdiction="US", product_category="food"
            ),
        )
        count, method = rulebook_service.ingest_rules_from_document(db, rulebook, data)
        rulebook_service.approve_rulebook(db, rulebook.id)
        print(f"created {rulebook.id}: {count} rules ({method}), approved")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--upload", action="store_true")
    parser.add_argument("--local", action="store_true")
    parser.add_argument("--api", default="http://localhost:8000")
    args = parser.parse_args()

    docx_path = write_docx()
    pdf_path = write_pdf()
    print(f"wrote {docx_path}")
    print(f"wrote {pdf_path}")
    if args.local:
        upload_local(docx_path)
    elif args.upload:
        upload(docx_path, args.api)


if __name__ == "__main__":
    main()
