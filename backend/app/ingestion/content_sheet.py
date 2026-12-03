"""Parse an approved product content sheet (xlsx) into a canonical spec.

Content sheets are semi-structured: label/value pairs scattered across a grid,
plus a nutrient table keyed by package size. We read by label rather than by
fixed cell address so small layout changes do not break ingestion.
"""

from __future__ import annotations

import io
import re
from typing import Any

import openpyxl

NUTRIENT_KEYS = {
    "calories": "calories",
    "total fat": "total_fat_g",
    "saturated fat": "saturated_fat_g",
    "trans fat": "trans_fat_g",
    "cholesterol": "cholesterol_mg",
    "sodium": "sodium_mg",
    "total carbohydrate": "total_carbohydrate_g",
    "dietary fiber": "dietary_fiber_g",
    "total sugars": "total_sugars_g",
    "incl. added sugars": "added_sugars_g",
    "added sugars": "added_sugars_g",
    "protein": "protein_g",
    "vitamin d": "vitamin_d_mcg",
    "calcium": "calcium_mg",
    "iron": "iron_mg",
    "potassium": "potassium_mg",
}

UNIT_BY_KEY = {
    "calories": "kcal",
    "total_fat_g": "g",
    "saturated_fat_g": "g",
    "trans_fat_g": "g",
    "cholesterol_mg": "mg",
    "sodium_mg": "mg",
    "total_carbohydrate_g": "g",
    "dietary_fiber_g": "g",
    "total_sugars_g": "g",
    "added_sugars_g": "g",
    "protein_g": "g",
    "vitamin_d_mcg": "mcg",
    "calcium_mg": "mg",
    "iron_mg": "mg",
    "potassium_mg": "mg",
}

LABEL_MAP = {
    "product name": "product_name",
    "brand": "brand",
    "country of market": "country",
    "upc / barcode": "upc",
    "ingredient list": "ingredients",
    "allergen information": "allergens",
    "storage instructions": "storage",
    "marketing copy": "marketing_copy",
    "dietary information": "dietary",
    "front/back panel claims & certifications": "claims",
    "nutrition panel format": "nutrition_format",
    "number of servings per package": "servings_per_package",
    "package size / net weight": "net_quantity",
    "serving size": "serving_size",
    "package type": "package_type",
    "language(s)": "language",
    "legal name / statement of identity": "statement_of_identity",
    "status": "status",
    "product type": "product_type",
    "end use": "end_use",
    "region/cluster": "region",
}


def _clean(value: Any) -> str | None:
    if value is None:
        return None
    text = re.sub(r"\s+", " ", str(value)).strip()
    return text or None


def _number(value: Any) -> float | None:
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    match = re.search(r"-?\d+(?:\.\d+)?", str(value))
    return float(match.group(0)) if match else None


def _scan_label_values(ws) -> dict[str, str]:
    """Collect label -> first non-empty cell to the right, across the sheet."""
    found: dict[str, str] = {}
    for row in ws.iter_rows():
        for cell in row:
            label = _clean(cell.value)
            if not label:
                continue
            key = LABEL_MAP.get(label.lower())
            if key is None or key in found:
                continue
            for offset in range(1, 4):
                neighbour = ws.cell(row=cell.row, column=cell.column + offset).value
                value = _clean(neighbour)
                if value:
                    found[key] = value
                    break
    return found


def _parse_nutrition(ws, net_quantity: str | None) -> dict[str, dict[str, Any]]:
    """Return every size column, keyed by its header label.

    Content sheets often carry several columns (e.g. 250g, 480g, 1000g) and the
    artwork panel may correspond to any of them. The comparator picks the best
    fit instead of guessing here.
    """
    header_row = None
    for row in ws.iter_rows(min_row=1, max_row=ws.max_row):
        for cell in row:
            if isinstance(cell.value, str) and "nutrient composition" in cell.value.lower():
                header_row = cell.row
                break
        if header_row:
            break
    if header_row is None:
        return {}

    size_columns: dict[str, int] = {}
    for col in range(1, ws.max_column + 1):
        label = _clean(ws.cell(row=header_row, column=col).value)
        if label and re.fullmatch(r"[\d.]+\s*(g|kg|oz|lb|ml|l)", label, re.I):
            size_columns[label.replace(" ", "").lower()] = col

    columns: dict[str, dict[str, Any]] = {}
    for size_label, col in size_columns.items():
        values: dict[str, Any] = {}
        for row in range(header_row + 1, ws.max_row + 1):
            label = _clean(ws.cell(row=row, column=1).value)
            if not label:
                continue
            key = NUTRIENT_KEYS.get(label.lower())
            if key is None:
                continue
            amount = _number(ws.cell(row=row, column=col).value)
            if amount is None:
                continue
            values[key] = {"value": amount, "unit": UNIT_BY_KEY.get(key, "")}
        if values:
            columns[size_label] = values

    return columns


def parse_content_sheet(data: bytes) -> dict[str, Any]:
    workbook = openpyxl.load_workbook(io.BytesIO(data), data_only=True)
    sheet = workbook.worksheets[0]
    fields = _scan_label_values(sheet)

    net_quantity = fields.get("net_quantity")
    nutrition_columns = _parse_nutrition(sheet, net_quantity)
    nutrition = {}
    if net_quantity and net_quantity.replace(" ", "").lower() in nutrition_columns:
        nutrition = nutrition_columns[net_quantity.replace(" ", "").lower()]
    elif nutrition_columns:
        nutrition = list(nutrition_columns.values())[0]

    claims = []
    if fields.get("claims"):
        claims = [c.strip() for c in re.split(r"[;,]", fields["claims"]) if c.strip()]

    return {
        "product_name": fields.get("product_name"),
        "brand": fields.get("brand"),
        "country": fields.get("country"),
        "net_quantity": net_quantity,
        "upc": fields.get("upc"),
        "ingredients": fields.get("ingredients"),
        "allergens": fields.get("allergens"),
        "storage": fields.get("storage"),
        "marketing_copy": fields.get("marketing_copy"),
        "dietary": fields.get("dietary"),
        "claims": claims,
        "nutrition_format": fields.get("nutrition_format"),
        "servings_per_package": _number(fields.get("servings_per_package")),
        "serving_size": fields.get("serving_size"),
        "package_type": fields.get("package_type"),
        "language": fields.get("language"),
        "statement_of_identity": fields.get("statement_of_identity"),
        "status": fields.get("status"),
        "product_type": fields.get("product_type"),
        "end_use": fields.get("end_use"),
        "region": fields.get("region"),
        "nutrition": nutrition,
        "nutrition_columns": nutrition_columns,
        "source": "content_sheet",
    }
