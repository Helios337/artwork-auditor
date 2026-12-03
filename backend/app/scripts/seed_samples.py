"""Generate the controlled sample corpus.

Five artworks, one per failure mode, plus a hand-curated rulebook. The rulebook
is deliberately small and traceable: every rule cites a real document. These
are test fixtures, not legal advice.

Usage:
    python -m app.scripts.seed_samples            # write files to samples/
    python -m app.scripts.seed_samples --upload   # also push to a running API
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import pymupdf

MM = 72 / 25.4
PAGE_W = 100 * MM
PAGE_H = 150 * MM

BRAND_BLUE = (0.05, 0.20, 0.45)
BRAND_RED = (0.75, 0.10, 0.12)
GREEN = (0.0, 0.45, 0.15)

SAMPLES_DIR = Path(__file__).resolve().parents[3] / "samples"


def _page(doc: pymupdf.Document, brand_colour=BRAND_BLUE) -> pymupdf.Page:
    page = doc.new_page(width=PAGE_W, height=PAGE_H)
    page.draw_rect(
        pymupdf.Rect(0, 0, PAGE_W, 22 * MM), color=None, fill=brand_colour, width=0
    )
    return page


def _text(page, x_mm, y_mm, text, size=6, colour=(0, 0, 0)):
    page.insert_text(
        (x_mm * MM, y_mm * MM), text, fontsize=size, fontname="helv", color=colour
    )


def _veg_logo(page, x_mm, y_mm):
    rect = pymupdf.Rect(x_mm * MM, y_mm * MM, (x_mm + 5) * MM, (y_mm + 5) * MM)
    page.draw_rect(rect, color=GREEN, fill=(1, 1, 1), width=1.2)
    centre = pymupdf.Point((x_mm + 2.5) * MM, (y_mm + 2.5) * MM)
    page.draw_circle(centre, 1.2 * MM, color=GREEN, fill=GREEN, width=0)


def _barcode(page, x_mm, y_mm):
    widths = [1, 2, 1, 3, 1, 2, 2, 1, 3, 1, 2, 1, 1, 3, 2, 1, 2, 1, 3, 1]
    cursor = x_mm
    for index, width in enumerate(widths):
        if index % 2 == 0:
            page.draw_rect(
                pymupdf.Rect(
                    cursor * MM, y_mm * MM, (cursor + width * 0.35) * MM, (y_mm + 12) * MM
                ),
                color=None,
                fill=(0, 0, 0),
                width=0,
            )
        cursor += width * 0.35 + 0.5


def _header(page, product: str, brand_colour=BRAND_BLUE):
    _text(page, 6, 14, "ESKO", size=22, colour=(1, 1, 1))
    _text(page, 6, 30, product, size=13)
    _text(page, 6, 36, "Muesli with almonds", size=8, colour=(0.3, 0.3, 0.3))


def _standard_block(page, *, net_qty="250 g", include_ingredients=True,
                    include_allergen=True, include_fssai=True,
                    include_manufacturer=True, include_mrp=True,
                    include_nutrition=True, include_veg=True,
                    net_qty_size=8):
    _text(page, 6, 46, "Best Before: 6 months from packaging", size=6)
    _text(page, 6, 52, f"Net Quantity: {net_qty}", size=net_qty_size)
    if include_mrp:
        _text(page, 6, 58, "MRP: Rs. 249.00 (Incl. of all taxes)", size=6)

    y = 68
    if include_ingredients:
        _text(page, 6, y, "Ingredients: Rolled oats, almonds (12%), honey,", size=6)
        _text(page, 6, y + 4, "sunflower oil, salt.", size=6)
        y += 12

    if include_allergen:
        _text(page, 6, y, "Allergen: Contains almonds. May contain traces", size=6)
        _text(page, 6, y + 4, "of other tree nuts.", size=6)
        y += 12

    if include_nutrition:
        _text(page, 6, y, "Nutrition per 100 g: Energy 402 kcal, Protein 11 g,", size=6)
        _text(page, 6, y + 4, "Carbohydrate 58 g, of which sugars 12 g, Fat 14 g.", size=6)
        y += 12

    if include_fssai:
        _text(page, 6, y, "FSSAI Lic. No. 10012345678901", size=6)
        y += 6

    if include_manufacturer:
        _text(page, 6, y, "Manufactured by Esko Foods Pvt Ltd, Plot 12,", size=6)
        _text(page, 6, y + 4, "Industrial Area, Pune 411001, India.", size=6)
        y += 12

    _text(page, 6, y, "Consumer care: care@eskofoods.example / 1800-000-000", size=6)
    if include_veg:
        _veg_logo(page, 88, 128)
    _barcode(page, 6, 132)


def _save(doc: pymupdf.Document, name: str) -> Path:
    SAMPLES_DIR.mkdir(parents=True, exist_ok=True)
    path = SAMPLES_DIR / name
    doc.save(path)
    doc.close()
    return path


def compliant() -> Path:
    doc = pymupdf.open()
    page = _page(doc)
    _header(page, "Almond Crunch Muesli")
    _standard_block(page)
    return _save(doc, "01_compliant.pdf")


def missing_declarations() -> Path:
    doc = pymupdf.open()
    page = _page(doc)
    _header(page, "Almond Crunch Muesli")
    _standard_block(
        page,
        include_ingredients=False,
        include_allergen=False,
        include_fssai=False,
        include_manufacturer=False,
    )
    return _save(doc, "02_missing_declarations.pdf")


def wrong_net_quantity() -> Path:
    doc = pymupdf.open()
    page = _page(doc)
    _header(page, "Almond Crunch Muesli")
    _standard_block(page, net_qty="200 g")
    return _save(doc, "03_wrong_net_quantity.pdf")


def claim_inconsistency() -> Path:
    doc = pymupdf.open()
    page = _page(doc)
    _header(page, "Almond Crunch Muesli")
    _text(page, 6, 41, "NO ADDED SUGAR", size=10, colour=BRAND_RED)
    _standard_block(page)
    # Ingredient list contradicts the claim.
    _text(page, 6, 86, "Ingredients: Rolled oats, almonds (12%), honey,", size=6)
    _text(page, 6, 90, "sugar, sunflower oil, salt.", size=6)
    return _save(doc, "04_claim_inconsistency.pdf")


def visual_issues() -> Path:
    doc = pymupdf.open()
    page = _page(doc, brand_colour=BRAND_RED)
    _header(page, "Almond Crunch Muesli", brand_colour=BRAND_RED)
    _standard_block(page, net_qty_size=3, include_veg=False)
    return _save(doc, "05_visual_issues.pdf")


RULEBOOK = {
    "title": "India Packaged Food - Controlled Sample Rulebook",
    "jurisdiction": "IN",
    "product_category": "food",
    "notes": "Test fixture. Each rule cites a real source; parameters are simplified.",
    "rules": [
        {
            "code": "LM-NETQTY-001",
            "category": "mandatory_declaration",
            "requirement": "Net quantity must be declared on the package.",
            "source_document": "Legal Metrology (Packaged Commodities) Rules, 2011",
            "source_page": "Rule 6(1)(b)",
            "jurisdiction": "IN",
            "product_category": "food",
            "severity": "critical",
            "validation_method": "deterministic",
            "params": {"field": "net_quantity"},
        },
        {
            "code": "LM-NETQTY-002",
            "category": "specification_match",
            "requirement": "Declared net quantity must match the approved specification.",
            "source_document": "Internal: Approved Product Specification",
            "source_page": "Spec v1",
            "jurisdiction": "IN",
            "product_category": "food",
            "severity": "critical",
            "validation_method": "deterministic",
            "params": {"field": "net_quantity", "compare": "spec"},
        },
        {
            "code": "LM-MRP-001",
            "category": "mandatory_declaration",
            "requirement": "Retail sale price must be declared.",
            "source_document": "Legal Metrology (Packaged Commodities) Rules, 2011",
            "source_page": "Rule 6(1)(e)",
            "jurisdiction": "IN",
            "product_category": "food",
            "severity": "high",
            "validation_method": "deterministic",
            "params": {"field": "mrp"},
        },
        {
            "code": "LM-MFG-001",
            "category": "mandatory_declaration",
            "requirement": "Name and address of the manufacturer or packer must be declared.",
            "source_document": "Legal Metrology (Packaged Commodities) Rules, 2011",
            "source_page": "Rule 6(1)(a)",
            "jurisdiction": "IN",
            "product_category": "food",
            "severity": "high",
            "validation_method": "deterministic",
            "params": {"field": "manufacturer"},
        },
        {
            "code": "FSSAI-LIC-001",
            "category": "mandatory_declaration",
            "requirement": "FSSAI licence number must appear, 14 digits.",
            "source_document": "FSS (Licensing and Registration) Regulations, 2011",
            "source_page": "Schedule 4",
            "jurisdiction": "IN",
            "product_category": "food",
            "severity": "critical",
            "validation_method": "deterministic",
            "params": {"field": "fssai_licence", "pattern": r"\b\d{14}\b"},
        },
        {
            "code": "FSSAI-ING-001",
            "category": "mandatory_declaration",
            "requirement": "A list of ingredients must be declared.",
            "source_document": "FSS (Labelling and Display) Regulations, 2020",
            "source_page": "Regulation 5(1)",
            "jurisdiction": "IN",
            "product_category": "food",
            "severity": "critical",
            "validation_method": "deterministic",
            "params": {"field": "ingredients"},
        },
        {
            "code": "FSSAI-ALLERGEN-001",
            "category": "mandatory_declaration",
            "requirement": "Declared allergens must be called out separately.",
            "source_document": "FSS (Labelling and Display) Regulations, 2020",
            "source_page": "Regulation 5(3)",
            "jurisdiction": "IN",
            "product_category": "food",
            "severity": "critical",
            "validation_method": "deterministic",
            "params": {"field": "allergens"},
        },
        {
            "code": "FSSAI-NUTRI-001",
            "category": "mandatory_declaration",
            "requirement": "Nutritional information per 100 g must be declared.",
            "source_document": "FSS (Labelling and Display) Regulations, 2020",
            "source_page": "Regulation 5(2)",
            "jurisdiction": "IN",
            "product_category": "food",
            "severity": "high",
            "validation_method": "deterministic",
            "params": {"field": "nutrition"},
        },
        {
            "code": "FSSAI-VEG-001",
            "category": "regulatory_logo",
            "requirement": "The vegetarian or non-vegetarian mark must be present.",
            "source_document": "FSS (Labelling and Display) Regulations, 2020",
            "source_page": "Regulation 5(4)",
            "jurisdiction": "IN",
            "product_category": "food",
            "severity": "high",
            "validation_method": "visual_measure",
            "params": {"logo": "veg_mark"},
        },
        {
            "code": "FSSAI-CLAIM-001",
            "category": "marketing_claim",
            "requirement": "A 'no added sugar' claim must not conflict with the ingredient list.",
            "source_document": "FSS (Advertising and Claims) Regulations, 2018",
            "source_page": "Schedule 1",
            "jurisdiction": "IN",
            "product_category": "food",
            "severity": "high",
            "validation_method": "semantic",
            "params": {"claim": "no added sugar", "conflicts_with": ["sugar", "honey"]},
        },
        {
            "code": "LM-FONT-001",
            "category": "typography",
            "requirement": "Net quantity text must be at least 1.5 mm high.",
            "source_document": "Legal Metrology (Packaged Commodities) Rules, 2011",
            "source_page": "Rule 9",
            "jurisdiction": "IN",
            "product_category": "food",
            "severity": "medium",
            "validation_method": "visual_measure",
            "params": {"field": "net_quantity", "min_height_mm": 1.5},
        },
        {
            "code": "BRAND-COLOR-001",
            "category": "brand_colour",
            "requirement": "The brand primary colour must be present on the pack.",
            "source_document": "Internal: Brand Guidelines v2",
            "source_page": "Section 3",
            "jurisdiction": "IN",
            "product_category": "food",
            "severity": "low",
            "validation_method": "visual_measure",
            "params": {"hex": "#0D3373", "delta_e": 6},
        },
    ],
}


def write_rulebook() -> Path:
    SAMPLES_DIR.mkdir(parents=True, exist_ok=True)
    path = SAMPLES_DIR / "sample_rulebook.json"
    path.write_text(json.dumps(RULEBOOK, indent=2) + "\n")
    return path


def upload(api: str) -> None:
    import httpx

    client = httpx.Client(base_url=api, timeout=60)
    rulebook = client.post(
        "/api/rulebooks/upload",
        files={"file": ("sample_rulebook.pdf", _rulebook_pdf(), "application/pdf")},
        data={
            "title": RULEBOOK["title"],
            "jurisdiction": RULEBOOK["jurisdiction"],
            "product_category": RULEBOOK["product_category"],
        },
    )
    rulebook.raise_for_status()
    rulebook_id = rulebook.json()["id"]

    for rule in RULEBOOK["rules"]:
        payload = {**rule, "jurisdiction": RULEBOOK["jurisdiction"]}
        response = client.post(f"/api/rulebooks/{rulebook_id}/rules", json=payload)
        response.raise_for_status()

    client.post(f"/api/rulebooks/{rulebook_id}/approve").raise_for_status()

    for path in sorted(SAMPLES_DIR.glob("0*.pdf")):
        with path.open("rb") as handle:
            response = client.post(
                "/api/artwork/upload",
                files={"file": (path.name, handle, "application/pdf")},
                data={"category": "food", "jurisdiction": "IN"},
            )
        response.raise_for_status()
        print(f"uploaded {path.name} -> {response.json()['id']}")

    print(f"rulebook {rulebook_id} approved with {len(RULEBOOK['rules'])} rules")


def _rulebook_pdf() -> bytes:
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    page.insert_text((72, 72), RULEBOOK["title"], fontsize=14)
    y = 110
    for rule in RULEBOOK["rules"]:
        page.insert_text((72, y), f"{rule['code']}: {rule['requirement']}", fontsize=8)
        y += 16
    data = doc.tobytes()
    doc.close()
    return data


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--upload", action="store_true")
    parser.add_argument("--api", default="http://localhost:8000")
    args = parser.parse_args()

    paths = [
        compliant(),
        missing_declarations(),
        wrong_net_quantity(),
        claim_inconsistency(),
        visual_issues(),
    ]
    rulebook = write_rulebook()
    for path in paths:
        print(f"wrote {path}")
    print(f"wrote {rulebook}")

    if args.upload:
        upload(args.api)


if __name__ == "__main__":
    main()
