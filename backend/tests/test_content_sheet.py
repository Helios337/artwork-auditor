from pathlib import Path

from app.ingestion.content_sheet import parse_content_sheet

REAL = Path(__file__).resolve().parents[2] / "samples" / "real"


def _spec():
    return parse_content_sheet((REAL / "dancingfish_content_sheet.xlsx").read_bytes())


def test_identity_fields():
    spec = _spec()
    assert spec["product_name"] == "Granola Berry Crunch"
    assert spec["brand"] == "Dancing Fish"
    assert spec["country"] == "United States"
    assert spec["net_quantity"] == "480g"
    assert spec["upc"] == "1 20000 00003 6"


def test_ingredients_and_allergens():
    spec = _spec()
    assert "Honey (9%)" in spec["ingredients"]
    assert "May Contain Almonds" in spec["allergens"]


def test_nutrition_columns_are_all_kept():
    spec = _spec()
    columns = spec["nutrition_columns"]
    assert "250g" in columns
    assert "480g" in columns
    assert "1000g" in columns
    # The 480g column is the package total, not the per-serving panel.
    assert columns["480g"]["total_fat_g"]["value"] == 28.8
    assert columns["250g"]["total_fat_g"]["value"] == 15.0


def test_claims_are_split():
    spec = _spec()
    assert "No Added Sugar" in spec["claims"]
    assert "USDA Organic" in spec["claims"]


def test_status_is_draft():
    spec = _spec()
    assert "draft" in spec["status"].lower()
