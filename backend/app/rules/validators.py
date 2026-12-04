"""Deterministic validators.

Each validator receives one rule, the extracted artwork fields and the approved
specification, and returns zero or more findings. A validator may only return a
confirmed issue ("open") when the evidence is unambiguous; otherwise it returns
"needs_review". The LLM is never involved here.
"""

# ruff: noqa: E501

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from app.extraction.field_extractor import DAILY_VALUES, Extraction, Field, Nutrient

MAJOR_ALLERGENS = {
    "milk": ["milk", "dairy", "whey", "casein", "lactose"],
    "egg": ["egg"],
    "fish": ["fish"],
    "crustacean": ["crustacean", "shrimp", "prawn", "crab", "lobster"],
    "tree nuts": ["almond", "pecan", "walnut", "cashew", "pistachio", "hazelnut", "brazil nut"],
    "peanut": ["peanut"],
    "wheat": ["wheat", "gluten"],
    "soy": ["soy", "soya"],
    "sesame": ["sesame"],
}

INGREDIENT_STOPWORDS = {
    "and", "or", "in", "of", "with", "the", "a", "an", "varying", "proportions",
    "natural", "flavoring", "flavouring", "ingredients", "contains", "may",
    "organic", "dried", "crystallized", "pink", "himalayan", "cane",
}

NUTRIENT_NAMES = {
    "total_fat_g": "Total Fat",
    "saturated_fat_g": "Saturated Fat",
    "cholesterol_mg": "Cholesterol",
    "sodium_mg": "Sodium",
    "total_carbohydrate_g": "Total Carbohydrate",
    "dietary_fiber_g": "Dietary Fiber",
    "added_sugars_g": "Added Sugars",
    "vitamin_d_mcg": "Vitamin D",
    "calcium_mg": "Calcium",
    "iron_mg": "Iron",
    "potassium_mg": "Potassium",
}


@dataclass
class RuleSpec:
    code: str
    severity: str
    params: dict[str, Any]
    requirement: str = ""


@dataclass
class EvidenceDraft:
    page_number: int | None
    bbox: dict[str, float] | None
    snippet: str | None = None
    source_ref: str | None = None


@dataclass
class FindingDraft:
    code: str
    title: str
    description: str
    expected: str | None
    detected: str | None
    severity: str
    confidence: float
    status: str
    recommended_fix: str | None = None
    evidence: list[EvidenceDraft] = field(default_factory=list)


def _evidence(field_value: Field | None, snippet: str | None = None) -> list[EvidenceDraft]:
    if field_value is None or field_value.bbox is None:
        return []
    return [
        EvidenceDraft(
            page_number=field_value.page_number,
            bbox=field_value.bbox,
            snippet=snippet or (field_value.raw or field_value.value),
        )
    ]


def _fail(rule: RuleSpec, **kwargs: Any) -> FindingDraft:
    return FindingDraft(code=rule.code, severity=rule.severity, status="open", **kwargs)


def _review(rule: RuleSpec, **kwargs: Any) -> FindingDraft:
    return FindingDraft(code=rule.code, severity=rule.severity, status="needs_review", **kwargs)


def _parse_quantity(text: str | None) -> tuple[float, str] | None:
    if not text:
        return None
    match = re.search(r"(\d+(?:\.\d+)?)\s*(kg|g|mg|oz|lb|ml|l)\b", text, re.I)
    if not match:
        return None
    return float(match.group(1)), match.group(2).lower()


def _singular(word: str) -> str:
    if word.endswith("ies") and len(word) > 4:
        return word[:-3] + "y"
    if word.endswith("s") and len(word) > 3:
        return word[:-1]
    return word


def _ingredient_tokens(text: str | None) -> set[str]:
    if not text:
        return set()
    text = re.sub(r"\([^)]*\)", " ", text.lower())
    text = re.sub(r"\d+(?:\.\d+)?\s*%", " ", text)
    words = re.findall(r"[a-z][a-z\-]+", text)
    return {_singular(w) for w in words if w not in INGREDIENT_STOPWORDS and len(w) > 2}


def _percent_pairs(text: str | None) -> dict[str, float]:
    if not text:
        return {}
    pairs = {}
    for match in re.finditer(r"([a-z][a-z \-]{2,30}?)\s*\((\d+(?:\.\d+)?)\s*%\)", text.lower()):
        pairs[match.group(1).strip()] = float(match.group(2))
    return pairs


# --- validators -----------------------------------------------------------


def net_quantity_qualifier(rule: RuleSpec, ex: Extraction, spec: dict) -> list[FindingDraft]:
    quantity = ex.fields.get("net_quantity")
    qualifier = ex.fields.get("net_qualifier")
    if not quantity or not quantity.value:
        return [
            _fail(
                rule,
                title="Net quantity not declared",
                description="No net quantity statement was found on the artwork.",
                expected="A net quantity declaration such as 'Net Wt 480 g (16.9 oz)'",
                detected="Not found",
                confidence=0.9,
                recommended_fix="Add a net quantity declaration to the principal display panel.",
            )
        ]
    if qualifier and qualifier.value:
        return []
    return [
        _fail(
            rule,
            title="Net quantity has no qualifier",
            description=(
                f"The artwork declares '{quantity.value}' without a 'Net Wt', 'Net Weight' "
                "or 'Net Quantity' qualifier. A bare weight is not a net quantity statement."
            ),
            expected="Net Wt 480 g (16.9 oz)",
            detected=quantity.value,
            confidence=0.9,
            recommended_fix="Prefix the declaration with 'Net Wt' and add the US customary equivalent.",
            evidence=_evidence(quantity),
        )
    ]


def net_quantity_dual_unit(rule: RuleSpec, ex: Extraction, spec: dict) -> list[FindingDraft]:
    quantity = ex.fields.get("net_quantity")
    dual = ex.fields.get("net_dual_unit")
    if not quantity or not quantity.value:
        return []
    if dual and dual.value:
        return []
    return [
        _fail(
            rule,
            title="Net quantity is not declared in both metric and US units",
            description=(
                f"Only '{quantity.value}' is declared. US food labels must express net "
                "quantity in both metric and US customary units."
            ),
            expected="480 g (16.9 oz)",
            detected=quantity.value,
            confidence=0.9,
            recommended_fix="Add the US customary equivalent in parentheses after the metric value.",
            evidence=_evidence(quantity),
        )
    ]


def net_quantity_matches_spec(rule: RuleSpec, ex: Extraction, spec: dict) -> list[FindingDraft]:
    declared = _parse_quantity((ex.fields.get("net_quantity") or Field("", None, None, None, 0, 1)).value)
    approved = _parse_quantity(spec.get("net_quantity"))
    if declared is None or approved is None:
        return [
            _review(
                rule,
                title="Net quantity could not be compared",
                description="The declared or approved net quantity is missing or unreadable.",
                expected=spec.get("net_quantity"),
                detected=(ex.fields.get("net_quantity") or Field("", None, None, None, 0, 1)).value,
                confidence=0.5,
            )
        ]
    if abs(declared[0] - approved[0]) < 0.001 and declared[1] == approved[1]:
        return []
    return [
        _fail(
            rule,
            title="Net quantity does not match the approved specification",
            description="The declared net quantity differs from the approved product specification.",
            expected=spec.get("net_quantity"),
            detected=f"{declared[0]:g} {declared[1]}",
            confidence=0.95,
            recommended_fix="Correct the net quantity to match the approved specification.",
            evidence=_evidence(ex.fields.get("net_quantity")),
        )
    ]


def font_min_mm(rule: RuleSpec, ex: Extraction, spec: dict) -> list[FindingDraft]:
    field_name = rule.params.get("field", "net_quantity")
    label = rule.params.get("label", field_name.replace("_", " "))
    minimum = float(rule.params.get("min_height_mm", 1.59))
    target = ex.fields.get(field_name)
    if not target or not target.value:
        return []
    size_mm = target.meta.get("size_mm")
    if size_mm is None:
        return [
            _review(
                rule,
                title=f"{label} type size cannot be measured",
                description=(
                    "The artwork has no vector text for this declaration, so physical "
                    "type size cannot be derived without a known scale."
                ),
                expected=f">= {minimum} mm",
                detected="Unmeasurable (raster artwork)",
                confidence=0.4,
            )
        ]
    if size_mm >= minimum:
        return []
    return [
        _fail(
            rule,
            title=f"{label} type is below the minimum height",
            description=f"The {label.lower()} is set at {size_mm} mm, below the {minimum} mm minimum.",
            expected=f">= {minimum} mm",
            detected=f"{size_mm} mm",
            confidence=0.9,
            recommended_fix=f"Increase the {label.lower()} type size.",
            evidence=_evidence(target),
        )
    ]


def field_present(rule: RuleSpec, ex: Extraction, spec: dict) -> list[FindingDraft]:
    name = rule.params["field"]
    label = rule.params.get("label", name)
    value = ex.fields.get(name)
    if value and value.value:
        return []
    return [
        _fail(
            rule,
            title=f"{label} is missing",
            description=f"No {label.lower()} was found on the artwork.",
            expected=f"{label} must be declared.",
            detected="Not found",
            confidence=0.9,
            recommended_fix=f"Add the {label.lower()} to the artwork.",
        )
    ]


def ingredients_match_spec(rule: RuleSpec, ex: Extraction, spec: dict) -> list[FindingDraft]:
    artwork = ex.fields.get("ingredients")
    if not artwork or not artwork.value:
        return []
    approved = spec.get("ingredients")
    if not approved:
        return [
            _review(
                rule,
                title="No approved specification linked",
                description=(
                    "The artwork has an ingredient list, but no approved product "
                    "specification is linked to this audit, so it cannot be compared."
                ),
                expected="An approved product specification with an ingredient list.",
                detected="Not linked",
                confidence=0.9,
                recommended_fix="Link the artwork to a product with an approved specification.",
                evidence=_evidence(artwork),
            )
        ]
    approved_tokens = _ingredient_tokens(approved)
    artwork_tokens = _ingredient_tokens(artwork.value)
    added = sorted(artwork_tokens - approved_tokens)
    removed = sorted(approved_tokens - artwork_tokens)

    percent_mismatch = []
    approved_pct = _percent_pairs(spec.get("ingredients"))
    artwork_pct = _percent_pairs(artwork.value)
    for name, value in approved_pct.items():
        if name in artwork_pct and abs(artwork_pct[name] - value) > 0.01:
            percent_mismatch.append(f"{name}: {value:g}% approved vs {artwork_pct[name]:g}% on pack")

    if not added and not removed and not percent_mismatch:
        return []

    parts = []
    if added:
        parts.append("added on artwork: " + ", ".join(added))
    if removed:
        parts.append("missing from artwork: " + ", ".join(removed))
    if percent_mismatch:
        parts.append("changed percentages: " + "; ".join(percent_mismatch))

    return [
        _fail(
            rule,
            title="Ingredient list does not match the approved specification",
            description="The artwork ingredient list differs from the approved specification. " + ". ".join(parts) + ".",
            expected=spec.get("ingredients"),
            detected=artwork.value,
            confidence=0.85,
            recommended_fix="Reconcile the ingredient list with the approved specification before release.",
            evidence=_evidence(artwork),
        )
    ]


def allergen_may_contain(rule: RuleSpec, ex: Extraction, spec: dict) -> list[FindingDraft]:
    ingredients = (ex.fields.get("ingredients") or Field("", None, None, None, 0, 1)).value or ""
    allergens = (ex.fields.get("allergens") or Field("", None, None, None, 0, 1)).value or ""
    if not ingredients or not allergens:
        return []

    present: list[str] = []
    for terms in MAJOR_ALLERGENS.values():
        for term in terms:
            if term in ingredients.lower():
                present.append(term)
    if not present:
        return []

    lowered = allergens.lower()
    without_may = lowered.replace("may contain", "")
    only_may_contain = [
        term
        for term in present
        if f"may contain {term}" in lowered and f"contains {term}" not in without_may
    ]
    if not only_may_contain:
        return []

    return [
        _review(
            rule,
            title="Allergens in the product are described only as 'May Contain'",
            description=(
                "The ingredient list contains "
                + ", ".join(only_may_contain)
                + ", but the allergen statement describes them as 'May Contain'. "
                "This reads as cross-contact language for allergens that are actual ingredients."
            ),
            expected="A 'Contains' statement for allergens present in the product.",
            detected=allergens,
            confidence=0.75,
            recommended_fix=(
                "Confirm whether this is intentional advisory language. If these are "
                "ingredients, declare them with 'Contains'."
            ),
            evidence=_evidence(ex.fields.get("allergens")),
        )
    ]


DIELINE_MARKERS = [
    "art orientation",
    "copy free",
    "front panel",
    "back panel",
    "left panel",
    "right panel",
    "bottom panel",
    "principal display panel",
    "dieline",
]


def dieline_artwork(rule: RuleSpec, ex: Extraction, spec: dict) -> list[FindingDraft]:
    from app.extraction.normalizer import compact_text

    compact = compact_text(ex.full_text)
    found = [marker for marker in DIELINE_MARKERS if compact_text(marker) in compact]
    status = (spec.get("status") or "").lower()
    if not found and "draft" not in status:
        return []
    return [
        _review(
            rule,
            title="Artwork is a dieline proof, not final released art",
            description=(
                "The file contains print guide marks ("
                + ", ".join(found[:5])
                + ") and the approved specification status is "
                + f"'{spec.get('status') or 'unknown'}'. A dieline proof cannot be approved for print."
            ),
            expected="Final released artwork with no guide marks.",
            detected=", ".join(found[:5]) or "Draft status",
            confidence=0.9,
            recommended_fix="Replace with the final released artwork before launch sign-off.",
            evidence=_evidence(ex.fields.get("net_quantity")),
        )
    ]


def nutrition_present(rule: RuleSpec, ex: Extraction, spec: dict) -> list[FindingDraft]:
    if ex.nutrition:
        return []
    return [
        _fail(
            rule,
            title="Nutrition Facts panel is missing",
            description="No nutrient declarations were found on the artwork.",
            expected="A US FDA Nutrition Facts panel.",
            detected="Not found",
            confidence=0.85,
            recommended_fix="Add the Nutrition Facts panel.",
        )
    ]


def serving_size_unit(rule: RuleSpec, ex: Extraction, spec: dict) -> list[FindingDraft]:
    serving = ex.fields.get("serving_size")
    if not serving or not serving.value:
        return []
    unit = serving.meta.get("unit") or ""
    if unit:
        return []
    return [
        _fail(
            rule,
            title="Serving size has no unit",
            description=(
                f"The nutrition panel declares 'Serving size {serving.meta.get('amount')}' "
                "without a unit. A serving size must state grams or millilitres."
            ),
            expected="Serving size 85 g",
            detected=serving.value,
            confidence=0.9,
            recommended_fix="Add the metric unit to the serving size.",
            evidence=_evidence(serving),
        )
    ]


def servings_consistency(rule: RuleSpec, ex: Extraction, spec: dict) -> list[FindingDraft]:
    serving = ex.fields.get("serving_size")
    servings = ex.fields.get("servings_per_container")
    quantity = _parse_quantity((ex.fields.get("net_quantity") or Field("", None, None, None, 0, 1)).value)
    if not serving or not servings or not quantity:
        return []
    amount = serving.meta.get("amount")
    unit = serving.meta.get("unit") or ""
    if not amount or not unit:
        return [
            _review(
                rule,
                title="Servings per container cannot be reconciled",
                description=(
                    "The serving size has no unit, so servings per container cannot be "
                    "checked against the net quantity."
                ),
                expected="servings x serving size = net quantity",
                detected=f"{servings.value} servings x {amount} (unit missing) vs {quantity[0]:g} {quantity[1]}",
                confidence=0.5,
                evidence=_evidence(servings),
            )
        ]
    total = float(servings.value) * float(amount)
    if abs(total - quantity[0]) / quantity[0] <= 0.1:
        return []
    return [
        _fail(
            rule,
            title="Servings per container does not match the net quantity",
            description=(
                f"{servings.value} servings of {amount:g}{unit} totals {total:g}{unit}, "
                f"but the pack declares {quantity[0]:g}{quantity[1]}."
            ),
            expected=f"{quantity[0]:g}{quantity[1]}",
            detected=f"{total:g}{unit}",
            confidence=0.85,
            recommended_fix="Correct the serving size or servings per container.",
            evidence=_evidence(servings),
        )
    ]


def nutrition_dv(rule: RuleSpec, ex: Extraction, spec: dict) -> list[FindingDraft]:
    mismatches: list[tuple[Nutrient, float]] = []
    for key, nutrient in ex.nutrition.items():
        if key not in DAILY_VALUES or nutrient.amount is None or nutrient.percent_dv is None:
            continue
        expected = round(nutrient.amount / DAILY_VALUES[key] * 100)
        if abs(expected - nutrient.percent_dv) > 2:
            mismatches.append((nutrient, expected))

    if not mismatches:
        return []

    lines = [
        f"{NUTRIENT_NAMES.get(n.key, n.key)}: {n.amount:g}{n.unit} implies {expected}% DV, printed {n.percent_dv:g}%"
        for n, expected in mismatches
    ]
    evidence = [
        EvidenceDraft(
            page_number=n.page_number,
            bbox=n.bbox,
            snippet=f"{NUTRIENT_NAMES.get(n.key, n.key)} {n.amount:g}{n.unit} {n.percent_dv:g}%",
        )
        for n, _ in mismatches
    ]
    confidence = min(n.confidence for n, _ in mismatches)
    return [
        _fail(
            rule,
            title="Nutrition % Daily Value column is inconsistent with the declared amounts",
            description=(
                f"{len(mismatches)} nutrient percentages do not match the declared amounts. "
                + "; ".join(lines)
                + "."
            ),
            expected="Percent DV computed from the declared amount and the FDA daily value.",
            detected="; ".join(lines),
            confidence=round(min(confidence, 0.9), 2),
            recommended_fix="Recompute the %DV column from the declared nutrient amounts.",
            evidence=evidence,
        )
    ]


def calories_consistency(rule: RuleSpec, ex: Extraction, spec: dict) -> list[FindingDraft]:
    calories = ex.nutrition.get("calories")
    fat = ex.nutrition.get("total_fat_g")
    carb = ex.nutrition.get("total_carbohydrate_g")
    protein = ex.nutrition.get("protein_g")
    values = [calories, fat, carb, protein]
    if any(v is None or v.amount is None for v in values):
        return []
    computed = 4 * carb.amount + 4 * protein.amount + 9 * fat.amount
    if calories.amount <= 0:
        return []
    if abs(computed - calories.amount) / calories.amount <= 0.25:
        return []

    evidence = [
        EvidenceDraft(page_number=v.page_number, bbox=v.bbox, snippet=f"{v.key} {v.amount:g}{v.unit or ''}")
        for v in values
        if v.bbox
    ]
    return [
        _fail(
            rule,
            title="Declared calories do not match the declared macronutrients",
            description=(
                f"Using Atwater factors (4/4/9), {carb.amount:g}g carbohydrate, "
                f"{protein.amount:g}g protein and {fat.amount:g}g fat give about "
                f"{computed:.0f} kcal, but the panel declares {calories.amount:g} kcal."
            ),
            expected=f"~{computed:.0f} kcal",
            detected=f"{calories.amount:g} kcal",
            confidence=0.85,
            recommended_fix="Recompute the nutrition panel from the recipe.",
            evidence=evidence,
        )
    ]


def macro_sum_vs_serving(rule: RuleSpec, ex: Extraction, spec: dict) -> list[FindingDraft]:
    serving = ex.fields.get("serving_size")
    fat = ex.nutrition.get("total_fat_g")
    carb = ex.nutrition.get("total_carbohydrate_g")
    protein = ex.nutrition.get("protein_g")
    values = [fat, carb, protein]
    if serving is None or not serving.meta.get("amount"):
        return []
    if any(v is None or v.amount is None for v in values):
        return []
    total = sum(v.amount for v in values)
    amount = float(serving.meta["amount"])
    if total <= amount * 1.05:
        return []

    unit = serving.meta.get("unit") or ""
    status = "open" if unit == "g" else "needs_review"
    draft = _fail if status == "open" else _review
    return [
        draft(
            rule,
            title="Declared macronutrients exceed the serving size",
            description=(
                f"Fat, carbohydrate and protein total {total:g}g per serving, "
                f"which is more than the declared serving size of {amount:g}{unit or ' (unit missing)'}."
            ),
            expected=f"<= {amount:g}{unit or 'g'}",
            detected=f"{total:g}g",
            confidence=0.8 if status == "open" else 0.6,
            recommended_fix="Recheck the serving size and nutrient amounts.",
            evidence=_evidence(serving)
            + [
                EvidenceDraft(page_number=v.page_number, bbox=v.bbox, snippet=f"{v.key} {v.amount:g}{v.unit or ''}")
                for v in values
                if v.bbox
            ],
        )
    ]


def foreign_nutrition(rule: RuleSpec, ex: Extraction, spec: dict) -> list[FindingDraft]:
    foreign = ex.fields.get("foreign_nutrition")
    if not foreign or not foreign.value:
        return []
    return [
        _fail(
            rule,
            title="Non-US nutrition format is present on a US market pack",
            description=(
                "The artwork carries a 'Typical Values per 100 g' panel with kJ, Fibre and "
                "Saturates. The approved specification calls for the US FDA Nutrition Facts "
                "format only."
            ),
            expected="US FDA Nutrition Facts panel only",
            detected=foreign.value,
            confidence=0.9,
            recommended_fix="Remove the EU/UK nutrition panel from the US artwork.",
            evidence=_evidence(foreign),
        )
    ]


def claim_conflict(rule: RuleSpec, ex: Extraction, spec: dict) -> list[FindingDraft]:
    claim = rule.params.get("claim", "").lower()
    conflicts = [term.lower() for term in rule.params.get("conflict_terms", [])]
    claims = (ex.fields.get("claims") or Field("", None, None, None, 0, 1)).value or ""
    ingredients = (ex.fields.get("ingredients") or Field("", None, None, None, 0, 1)).value or ""
    if claim not in claims.lower():
        return []

    found = [term for term in conflicts if term in ingredients.lower()]
    added_sugars = ex.nutrition.get("added_sugars_g")
    if added_sugars and added_sugars.amount and added_sugars.amount > 0:
        found.append(f"declared added sugars {added_sugars.amount:g}{added_sugars.unit}")
    if not found:
        return []

    return [
        _fail(
            rule,
            title=f"'{rule.params.get('claim', '')}' claim conflicts with the ingredient list",
            description=(
                f"The pack claims '{claim}' but the ingredients include "
                + ", ".join(found)
                + ". These are added sugars."
            ),
            expected="No added-sugar ingredients, or removal of the claim.",
            detected=", ".join(found),
            confidence=0.9,
            recommended_fix="Remove the claim or reformulate without added sugars.",
            evidence=_evidence(ex.fields.get("claims")) + _evidence(ex.fields.get("ingredients")),
        )
    ]


def manufacturer_address(rule: RuleSpec, ex: Extraction, spec: dict) -> list[FindingDraft]:
    manufacturer = ex.fields.get("manufacturer")
    address = ex.fields.get("address")
    if not manufacturer or not manufacturer.value:
        return [
            _fail(
                rule,
                title="Manufacturer or distributor is not declared",
                description="No manufacturer or distributor statement was found.",
                expected="Name and place of business of the manufacturer or distributor.",
                detected="Not found",
                confidence=0.85,
                recommended_fix="Add the manufacturer name and address.",
            )
        ]
    if address and address.value:
        return []
    return [
        _fail(
            rule,
            title="Manufacturer place of business is missing",
            description=(
                f"The pack names '{manufacturer.value}' but gives no city, state and ZIP. "
                "US food labels must declare the place of business."
            ),
            expected="Dancing Fish Granola Co., City, ST 00000",
            detected=manufacturer.value,
            confidence=0.85,
            recommended_fix="Add the city, state and ZIP code.",
            evidence=_evidence(manufacturer),
        )
    ]


def upc_check(rule: RuleSpec, ex: Extraction, spec: dict) -> list[FindingDraft]:
    # Prefer a decoded barcode over text-layer digits.
    barcode = ex.fields.get("barcode")
    upc = barcode if barcode and barcode.value else ex.fields.get("upc")
    if not upc or not upc.value:
        return [
            _review(
                rule,
                title="Barcode could not be decoded",
                description=(
                    "No barcode was decoded from the artwork. The check digit cannot be "
                    "verified automatically."
                ),
                expected="A valid UPC-A or EAN-13 with a correct check digit.",
                detected="Not decoded",
                confidence=0.4,
                recommended_fix="Verify the barcode against the approved UPC.",
            )
        ]

    digits = re.sub(r"\D", "", upc.value)
    if len(digits) not in (12, 13):
        return [
            _review(
                rule,
                title="Barcode is not UPC-A or EAN-13",
                description=f"Decoded '{upc.value}', which is not 12 or 13 digits.",
                expected="12 or 13 digits",
                detected=upc.value,
                confidence=0.6,
            )
        ]

    body = [int(d) for d in digits[:-1]]
    if len(digits) == 12:
        total = sum(body[0::2]) * 3 + sum(body[1::2])
    else:
        total = sum(body[0::2]) + sum(body[1::2]) * 3
    check = (10 - total % 10) % 10
    if check != int(digits[-1]):
        return [
            _fail(
                rule,
                title="Barcode check digit is invalid",
                description=f"The barcode {digits} fails the check-digit test; expected {check}.",
                expected=str(check),
                detected=digits[-1],
                confidence=0.95,
                recommended_fix="Regenerate the barcode from the approved UPC.",
                evidence=_evidence(upc),
            )
        ]

    approved = re.sub(r"\D", "", spec.get("upc") or "").lstrip("0")
    if approved and digits.lstrip("0") != approved:
        return [
            _fail(
                rule,
                title="Barcode does not match the approved UPC",
                description=(
                    f"The artwork encodes {digits}, but the approved specification is "
                    f"{spec.get('upc')}."
                ),
                expected=spec.get("upc"),
                detected=digits,
                confidence=0.95,
                recommended_fix="Correct the barcode to match the approved UPC.",
                evidence=_evidence(upc),
            )
        ]
    return []


def statement_of_identity(rule: RuleSpec, ex: Extraction, spec: dict) -> list[FindingDraft]:
    identity = spec.get("statement_of_identity") or spec.get("product_name")
    if not identity:
        return []
    tokens = [t for t in re.findall(r"[A-Za-z]{3,}", identity) if t.lower() not in {"granola"}]
    text = ex.full_text.lower()
    missing = [t for t in tokens if t.lower() not in text]
    if not missing:
        return []
    return [
        _fail(
            rule,
            title="Statement of identity does not match the approved product name",
            description=f"The artwork is missing '{', '.join(missing)}' from the approved statement of identity.",
            expected=identity,
            detected=", ".join(missing) + " not found",
            confidence=0.8,
            recommended_fix="Correct the product name on the principal display panel.",
        )
    ]


def brand_present(rule: RuleSpec, ex: Extraction, spec: dict) -> list[FindingDraft]:
    brand = spec.get("brand")
    if not brand:
        return []
    tokens = [t for t in re.findall(r"[A-Za-z]{3,}", brand)]
    text = ex.full_text.lower()
    if all(t.lower() in text for t in tokens):
        return []
    return [
        _fail(
            rule,
            title="Brand name is missing",
            description=f"The brand '{brand}' was not found on the artwork.",
            expected=brand,
            detected="Not found",
            confidence=0.8,
            recommended_fix="Add the brand name.",
        )
    ]


def logo_present(rule: RuleSpec, ex: Extraction, spec: dict) -> list[FindingDraft]:
    name = rule.params["logo"]
    library = ex.fields.get("vision_logo_library")
    if library and library.value == "not_configured":
        return [
            _review(
                rule,
                title=f"Logo '{name}' could not be verified",
                description=(
                    "No logo asset library is configured, so logo presence cannot be "
                    "checked automatically. Add the seal to var/brand_assets/logos/."
                ),
                expected=f"'{name}' present on the artwork",
                detected="Not verifiable (no templates)",
                confidence=0.4,
                recommended_fix=f"Add the '{name}' template to the logo asset library.",
            )
        ]

    detected = ex.fields.get(f"logo:{name}")
    if detected and detected.value == "detected":
        return []
    return [
        _review(
            rule,
            title=f"Required logo '{name}' not detected",
            description=(
                f"The '{name}' mark was not found by template matching. Detection can "
                "miss rotated or recoloured marks, so this needs a human check."
            ),
            expected=f"'{name}' present",
            detected="Not detected",
            confidence=0.6,
            recommended_fix=f"Confirm the '{name}' mark is present and correctly placed.",
        )
    ]


def colour_match(rule: RuleSpec, ex: Extraction, spec: dict) -> list[FindingDraft]:
    from app.vision.colour_analyzer import closest

    target = rule.params["hex"]
    tolerance = float(rule.params.get("delta_e", 6))
    field = ex.fields.get("dominant_colours")
    if not field or not field.value:
        return [
            _review(
                rule,
                title="Brand colour could not be measured",
                description="No rendered page was available for colour sampling.",
                expected=target,
                detected="Not measured",
                confidence=0.4,
            )
        ]

    colours = field.meta.get("colours") or []
    found_hex, share, distance = closest(colours, target)
    if distance <= tolerance:
        return []
    return [
        _fail(
            rule,
            title="Brand colour is not present within tolerance",
            description=(
                f"The closest colour on the pack is {found_hex} (delta-E {distance:.1f}), "
                f"outside the allowed {tolerance} from {target}."
            ),
            expected=f"{target} (delta-E <= {tolerance})",
            detected=f"{found_hex} (delta-E {distance:.1f}, {share:.0%} of page)",
            confidence=0.75,
            recommended_fix=f"Use the approved brand colour {target}.",
        )
    ]


def _marketing_text(ex: Extraction) -> str:
    """Full text minus the ingredient list, so ingredient words do not count as claims."""
    ingredients = (ex.fields.get("ingredients") or Field("", None, None, None, 0, 1)).value or ""
    text = ex.full_text.lower()
    if ingredients:
        text = text.replace(ingredients.lower(), " ")
    return text


def prohibited_terms(rule: RuleSpec, ex: Extraction, spec: dict) -> list[FindingDraft]:
    terms = [term.lower() for term in rule.params.get("terms", [])]
    if not terms:
        return []
    text = _marketing_text(ex)
    found = [term for term in terms if term in text]
    if not found:
        return []
    return [
        _fail(
            rule,
            title="Prohibited marketing term used",
            description="The artwork contains terms the company rulebook prohibits: " + ", ".join(found) + ".",
            expected="None of: " + ", ".join(terms),
            detected=", ".join(found),
            confidence=0.85,
            recommended_fix="Remove or replace the prohibited term.",
            evidence=_evidence(ex.fields.get("claims")),
        )
    ]


def claim_requires_logo(rule: RuleSpec, ex: Extraction, spec: dict) -> list[FindingDraft]:
    claim = rule.params.get("claim", "").lower()
    logo = rule.params.get("logo", "")
    marketing = _marketing_text(ex)
    if claim not in marketing:
        return []
    detected = ex.fields.get(f"logo:{logo}")
    if detected and detected.value == "detected":
        return []
    return [
        _review(
            rule,
            title=f"'{claim}' claim requires the '{logo}' mark",
            description=(
                f"The pack claims '{claim}' but the '{logo}' mark was not detected. "
                "Confirm the certification mark is present."
            ),
            expected=f"'{logo}' mark present",
            detected="Not detected",
            confidence=0.7,
            recommended_fix=f"Add the '{logo}' mark or remove the claim.",
            evidence=_evidence(ex.fields.get("claims")),
        )
    ]


REGISTRY = {
    "net_quantity_qualifier": net_quantity_qualifier,
    "net_quantity_dual_unit": net_quantity_dual_unit,
    "net_quantity_matches_spec": net_quantity_matches_spec,
    "font_min_mm": font_min_mm,
    "field_present": field_present,
    "nutrition_present": nutrition_present,
    "dieline_artwork": dieline_artwork,
    "ingredients_match_spec": ingredients_match_spec,
    "allergen_may_contain": allergen_may_contain,
    "serving_size_unit": serving_size_unit,
    "servings_consistency": servings_consistency,
    "nutrition_dv": nutrition_dv,
    "calories_consistency": calories_consistency,
    "macro_sum_vs_serving": macro_sum_vs_serving,
    "foreign_nutrition": foreign_nutrition,
    "claim_conflict": claim_conflict,
    "manufacturer_address": manufacturer_address,
    "upc_check": upc_check,
    "statement_of_identity": statement_of_identity,
    "brand_present": brand_present,
    "logo_present": logo_present,
    "colour_match": colour_match,
    "prohibited_terms": prohibited_terms,
    "claim_requires_logo": claim_requires_logo,
}
