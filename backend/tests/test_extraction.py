from pathlib import Path

import pytest

from app.extraction.field_extractor import extract
from app.vision.pdf_parser import render_pdf

REAL = Path(__file__).resolve().parents[2] / "samples" / "real"


@pytest.fixture(scope="module")
def extraction():
    pages = render_pdf((REAL / "dancingfish_carton.pdf").read_bytes(), dpi=200)
    return extract(pages)


def test_net_quantity_and_type_size(extraction):
    quantity = extraction.fields["net_quantity"]
    assert quantity.value == "480g"
    assert quantity.bbox is not None
    # 12.36 pt at 72 pt/inch is 4.36 mm.
    assert 4.0 < quantity.meta["size_mm"] < 4.7


def test_missing_net_qualifier(extraction):
    assert extraction.fields["net_qualifier"].value is None
    assert extraction.fields["net_dual_unit"].value is None


def test_ingredients_capture_artwork_variants(extraction):
    ingredients = extraction.fields["ingredients"].value
    assert "Walnuts" in ingredients
    assert "Honey (1%)" in ingredients
    assert "Pumpkin Seeds" in ingredients


def test_allergen_statement(extraction):
    allergens = extraction.fields["allergens"].value
    assert "May Contain Almonds" in allergens


def test_serving_size_has_no_unit(extraction):
    serving = extraction.fields["serving_size"]
    assert serving.meta["amount"] == 85.0
    assert serving.meta["unit"] == ""


def test_nutrition_values_and_percentages(extraction):
    fat = extraction.nutrition["total_fat_g"]
    assert fat.amount == 15.0
    assert fat.percent_dv == 2.2
    assert extraction.nutrition["calories"].amount == 166.0
    assert extraction.nutrition["sodium_mg"].amount == 23.0
    assert extraction.nutrition["protein_g"].amount == 34.0
    # Trans fat and total sugars have no %DV column.
    assert extraction.nutrition["trans_fat_g"].percent_dv is None
    assert extraction.nutrition["total_sugars_g"].percent_dv is None


def test_foreign_nutrition_markers(extraction):
    assert extraction.fields["foreign_nutrition"].value is not None
    assert "typicalvalues" in extraction.fields["foreign_nutrition"].value


def test_manufacturer_without_address(extraction):
    assert "DANCING FISH" in extraction.fields["manufacturer"].value
    assert extraction.fields["address"].value is None


def test_claims(extraction):
    claims = extraction.fields["claims"].value
    assert "NO ADDED SUGAR" in claims
    assert "GMO FREE" in claims


def test_evidence_boxes_are_in_pixel_space(extraction):
    box = extraction.fields["net_quantity"].bbox
    # Rendered at 200 dpi, so a 456 mm page is about 3590 px wide.
    assert box["x1"] > box["x0"]
    assert box["x1"] < 4000
