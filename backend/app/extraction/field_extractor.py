"""Extract structured fields from artwork text, with evidence coordinates.

Every value carries a confidence. Where the source is ambiguous (interleaved
panels, missing units, multiple candidate values) confidence is lowered so the
compliance engine routes it to human review instead of asserting a verdict.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from app.extraction.normalizer import compact_text, normalize_text
from app.vision.pdf_parser import RenderedPage, TextSpan

# FDA daily values used to recompute %DV from declared amounts.
DAILY_VALUES = {
    "total_fat_g": 78.0,
    "saturated_fat_g": 20.0,
    "cholesterol_mg": 300.0,
    "sodium_mg": 2300.0,
    "total_carbohydrate_g": 275.0,
    "dietary_fiber_g": 28.0,
    "added_sugars_g": 50.0,
    "vitamin_d_mcg": 20.0,
    "calcium_mg": 1300.0,
    "iron_mg": 18.0,
    "potassium_mg": 4700.0,
}

NUTRIENT_LABELS = {
    "calories": ("Calories", "kcal"),
    "total_fat_g": ("Total Fat", "g"),
    "saturated_fat_g": ("Saturated Fat", "g"),
    "trans_fat_g": ("Trans Fat", "g"),
    "cholesterol_mg": ("Cholesterol", "mg"),
    "sodium_mg": ("Sodium", "mg"),
    "total_carbohydrate_g": ("Total Carbohydrate", "g"),
    "dietary_fiber_g": ("Dietary Fiber", "g"),
    "total_sugars_g": ("Total Sugars", "g"),
    "added_sugars_g": ("Added Sugars", "g"),
    "protein_g": ("Protein", "g"),
    "vitamin_d_mcg": ("Vitamin D", "mcg"),
    "calcium_mg": ("Calcium", "mg"),
    "iron_mg": ("Iron", "mg"),
    "potassium_mg": ("Potassium", "mg"),
}

CLAIM_PHRASES = [
    "NO ADDED SUGAR",
    "GMO FREE",
    "OVEN BAKED",
    "CERTIFIED VEGAN",
    "USDA ORGANIC",
    "NON GMO",
    "GLUTEN FREE",
]

FOREIGN_NUTRITION_MARKERS = ["typicalvalues", "per100g", "kj/", "fibre", "saturates"]


@dataclass
class Field:
    name: str
    value: str | None
    raw: str | None
    bbox: dict[str, float] | None
    confidence: float
    page_number: int
    meta: dict[str, Any] = field(default_factory=dict)


@dataclass
class Nutrient:
    key: str
    amount: float | None
    unit: str | None
    percent_dv: float | None
    bbox: dict[str, float] | None
    confidence: float
    page_number: int = 1


@dataclass
class Extraction:
    fields: dict[str, Field]
    nutrition: dict[str, Nutrient]
    full_text: str
    page_count: int


@dataclass
class PageText:
    page_number: int
    dpi: int
    width_px: int
    height_px: int
    text: str
    compact: str
    spans: list[TextSpan]
    is_ocr: bool = False

    @property
    def scale(self) -> float:
        return (self.dpi or 72) / 72.0


def _to_px(bbox: tuple[float, float, float, float], scale: float) -> dict[str, float]:
    x0, y0, x1, y1 = bbox
    return {
        "x0": round(x0 * scale, 1),
        "y0": round(y0 * scale, 1),
        "x1": round(x1 * scale, 1),
        "y1": round(y1 * scale, 1),
    }


def _union(boxes: list[dict[str, float]]) -> dict[str, float] | None:
    if not boxes:
        return None
    return {
        "x0": min(b["x0"] for b in boxes),
        "y0": min(b["y0"] for b in boxes),
        "x1": max(b["x1"] for b in boxes),
        "y1": max(b["y1"] for b in boxes),
    }


def _find_span(page: PageText, needle: str) -> TextSpan | None:
    target = compact_text(needle)
    if not target:
        return None
    for span in page.spans:
        if target in compact_text(span.text):
            return span
    return None


def _bbox_for(page: PageText, needle: str) -> dict[str, float] | None:
    span = _find_span(page, needle)
    return _to_px(span.bbox, page.scale) if span else None


def _build_page(page: RenderedPage) -> PageText:
    text = normalize_text(" ".join(span.text for span in page.spans))
    return PageText(
        page_number=page.page_number,
        dpi=page.dpi,
        width_px=page.width_px,
        height_px=page.height_px,
        text=text,
        compact=compact_text(text),
        spans=page.spans,
        is_ocr=page.is_ocr,
    )


def _extract_net_quantity(page: PageText) -> Field:
    """Pick the largest standalone quantity on the page.

    Nutrition values are also quantities, but they are set in smaller type than
    the net quantity statement on a principal display panel.
    """
    pattern = re.compile(r"^(\d+(?:\.\d+)?)\s*(kg|g|mg|oz|lb|ml|l)$", re.I)
    best: tuple[float, str, TextSpan] | None = None
    for span in page.spans:
        match = pattern.match(span.text.strip())
        if not match:
            continue
        if best is None or span.size_pt > best[0]:
            best = (span.size_pt, span.text.strip(), span)

    if best is None:
        return Field("net_quantity", None, None, None, 0.0, page.page_number)

    size_pt, text, span = best
    meta: dict[str, Any] = {}
    if size_pt > 0:
        meta = {"size_pt": round(size_pt, 2), "size_mm": round(size_pt * 25.4 / 72, 2)}
    return Field(
        name="net_quantity",
        value=text,
        raw=text,
        bbox=_to_px(span.bbox, page.scale),
        confidence=0.95,
        page_number=page.page_number,
        meta=meta,
    )


def _extract_nutrition(page: PageText) -> dict[str, Nutrient]:
    nutrition: dict[str, Nutrient] = {}
    for key, (label, unit) in NUTRIENT_LABELS.items():
        if key == "added_sugars_g":
            # US panels print "Incl. 0g Added Sugars", number before the label.
            special = re.search(
                r"(?:Incl\.?\s*)?([\d.]+)\s*g\s*Added Sugars", page.text, re.I
            )
            if special:
                span = _find_span(page, special.group(1))
                pct = re.search(r"Added Sugars[^%]{0,20}([\d.]+)\s*%", page.text, re.I)
                nutrition[key] = Nutrient(
                    key=key,
                    amount=float(special.group(1)),
                    unit=unit,
                    percent_dv=float(pct.group(1)) if pct else None,
                    bbox=_to_px(span.bbox, page.scale) if span else None,
                    confidence=0.9,
                    page_number=page.page_number,
                )
                continue

        matches = list(
            re.finditer(
                rf"{re.escape(label)}[^0-9]{{0,30}}([\d.]+)\s*({unit})?",
                page.text,
                re.I,
            )
        )
        if not matches:
            continue

        # Prefer the match set in the largest type: the US panel is larger than
        # the EU panel on this dieline.
        scored: list[tuple[float, re.Match[str]]] = []
        for match in matches:
            span = _find_span(page, match.group(1))
            size = span.size_pt if span else 0.0
            scored.append((size, match))
        scored.sort(key=lambda item: item[0], reverse=True)
        size, match = scored[0]

        amount = float(match.group(1))
        span = _find_span(page, match.group(1))
        bbox = _to_px(span.bbox, page.scale) if span else None

        percent = None
        percent_confidence = 0.0
        # Only nutrients with a defined daily value carry a %DV column.
        if key in DAILY_VALUES:
            pct_match = re.search(
                rf"{re.escape(label)}[^%]{{0,90}}?([\d.]+)\s*%", page.text, re.I
            )
            if pct_match:
                percent = float(pct_match.group(1))
                distance = pct_match.start(1) - match.end(1)
                percent_confidence = 0.85 if 0 <= distance <= 60 else 0.6

        confidence = 0.9 if len({m.group(1) for m in matches}) == 1 else 0.6
        nutrition[key] = Nutrient(
            key=key,
            amount=amount,
            unit=unit,
            percent_dv=percent,
            bbox=bbox,
            confidence=min(confidence, percent_confidence or confidence),
            page_number=page.page_number,
        )
    return nutrition


def _size_meta(span: TextSpan | None) -> dict[str, Any]:
    """Physical type size. OCR has no scale, so it contributes no size."""
    if span is None or span.size_pt <= 0:
        return {}
    return {
        "size_pt": round(span.size_pt, 2),
        "size_mm": round(span.size_pt * 25.4 / 72, 2),
    }


def _extract_page(page: PageText) -> tuple[dict[str, Field], dict[str, Nutrient]]:
    fields: dict[str, Field] = {}
    text = page.text

    fields["net_quantity"] = _extract_net_quantity(page)

    qualifier = re.search(r"\bnet\s*(wt|weight|quantity|contents)\b", text, re.I)
    fields["net_qualifier"] = Field(
        "net_qualifier",
        qualifier.group(0) if qualifier else None,
        qualifier.group(0) if qualifier else None,
        _bbox_for(page, qualifier.group(0)) if qualifier else None,
        0.95 if qualifier else 0.9,
        page.page_number,
    )

    dual = re.search(
        r"(\d+(?:\.\d+)?\s*(?:g|kg|ml|l))\s*[\(\[]?\s*(\d+(?:\.\d+)?\s*(?:oz|lb))",
        text,
        re.I,
    ) or re.search(
        r"(\d+(?:\.\d+)?\s*(?:oz|lb))\s*[\(\[]?\s*(\d+(?:\.\d+)?\s*(?:g|kg|ml|l))",
        text,
        re.I,
    )
    fields["net_dual_unit"] = Field(
        "net_dual_unit",
        dual.group(0) if dual else None,
        dual.group(0) if dual else None,
        _bbox_for(page, dual.group(0)) if dual else None,
        0.9,
        page.page_number,
    )

    ingredients = re.search(r"INGREDIENTS:(.*?)(?:ALLERGEN|$)", text, re.I | re.S)
    ingredient_span = _find_span(page, "INGREDIENTS:") if ingredients else None
    fields["ingredients"] = Field(
        "ingredients",
        ingredients.group(1).strip() if ingredients else None,
        ingredients.group(0)[:2000] if ingredients else None,
        _to_px(ingredient_span.bbox, page.scale) if ingredient_span else None,
        0.9 if ingredients else 0.0,
        page.page_number,
        meta=_size_meta(ingredient_span),
    )

    allergens = re.search(
        r"ALLERGEN INFORMATION:(.*?)(?:DIETARY INFORMATION:|$)", text, re.I | re.S
    )
    allergen_span = _find_span(page, "ALLERGEN INFORMATION:") if allergens else None
    fields["allergens"] = Field(
        "allergens",
        allergens.group(1).strip() if allergens else None,
        allergens.group(0)[:2000] if allergens else None,
        _to_px(allergen_span.bbox, page.scale) if allergen_span else None,
        0.9 if allergens else 0.0,
        page.page_number,
        meta=_size_meta(allergen_span),
    )

    claims = [phrase for phrase in CLAIM_PHRASES if compact_text(phrase) in page.compact]
    fields["claims"] = Field(
        "claims",
        ", ".join(claims) if claims else None,
        ", ".join(claims) if claims else None,
        _bbox_for(page, claims[0].split()[0]) if claims else None,
        0.9,
        page.page_number,
    )

    serving = re.search(
        r"serving size\s*([\d.]+)\s*(g|ml|oz|lb|kg|l)?\b", text, re.I
    )
    serving_unit = (serving.group(2) or "").strip().lower() if serving else ""
    fields["serving_size"] = Field(
        "serving_size",
        f"{serving.group(1)} {serving_unit}".strip() if serving else None,
        serving.group(0) if serving else None,
        _bbox_for(page, "Serving size") if serving else None,
        0.85 if serving else 0.0,
        page.page_number,
        meta={"amount": float(serving.group(1)) if serving else None, "unit": serving_unit},
    )

    servings = re.search(r"(\d+)\s*servings per container", text, re.I)
    fields["servings_per_container"] = Field(
        "servings_per_container",
        servings.group(1) if servings else None,
        servings.group(0) if servings else None,
        _bbox_for(page, "servings per container") if servings else None,
        0.9 if servings else 0.0,
        page.page_number,
    )

    manufacturer = re.search(
        r"PRODUCED BY\s+([A-Z][A-Z0-9 .,&'\-]{3,80}?)(?=\s+(?:Start|All our|Store|$))",
        text,
    )
    fields["manufacturer"] = Field(
        "manufacturer",
        manufacturer.group(1).strip() if manufacturer else None,
        manufacturer.group(0) if manufacturer else None,
        _bbox_for(page, "PRODUCED BY") if manufacturer else None,
        0.85 if manufacturer else 0.0,
        page.page_number,
    )

    address = re.search(r"\b([A-Z][a-z]+(?: [A-Z][a-z]+)*),\s*([A-Z]{2})\s*(\d{5})\b", text)
    fields["address"] = Field(
        "address",
        address.group(0) if address else None,
        address.group(0) if address else None,
        _bbox_for(page, address.group(0)) if address else None,
        0.9 if address else 0.85,
        page.page_number,
    )

    upc = re.search(r"\b(\d{12})\b", text) or re.search(
        r"\b(\d)\s?(\d{5})\s?(\d{5})\s?(\d)\b", text
    )
    fields["upc"] = Field(
        "upc",
        "".join(upc.groups()) if upc else None,
        upc.group(0) if upc else None,
        _bbox_for(page, upc.group(0)) if upc else None,
        0.8 if upc else 0.4,
        page.page_number,
    )

    foreign = [marker for marker in FOREIGN_NUTRITION_MARKERS if marker in page.compact]
    fields["foreign_nutrition"] = Field(
        "foreign_nutrition",
        ", ".join(foreign) if foreign else None,
        ", ".join(foreign) if foreign else None,
        _bbox_for(page, "Typical Values") if foreign else None,
        0.9,
        page.page_number,
    )

    nutrition = _extract_nutrition(page)

    source = "ocr" if page.is_ocr else "pdf_text"
    factor = 0.9 if page.is_ocr else 1.0
    for field_value in fields.values():
        field_value.meta["source"] = source
        if field_value.confidence:
            field_value.confidence = round(field_value.confidence * factor, 2)
    for nutrient in nutrition.values():
        if nutrient.confidence:
            nutrient.confidence = round(nutrient.confidence * factor, 2)

    return fields, nutrition


def extract(pages: list[RenderedPage]) -> Extraction:
    all_fields: dict[str, Field] = {}
    all_nutrition: dict[str, Nutrient] = {}
    texts: list[str] = []

    for rendered in pages:
        page = _build_page(rendered)
        texts.append(page.text)
        fields, nutrition = _extract_page(page)
        for name, value in fields.items():
            current = all_fields.get(name)
            if current is None or value.confidence > current.confidence:
                all_fields[name] = value
        for key, value in nutrition.items():
            current = all_nutrition.get(key)
            if current is None or value.confidence > current.confidence:
                all_nutrition[key] = value

    return Extraction(
        fields=all_fields,
        nutrition=all_nutrition,
        full_text=" ".join(texts),
        page_count=len(pages),
    )
