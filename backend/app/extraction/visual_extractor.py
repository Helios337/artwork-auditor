"""Visual facts extracted from rendered pages: logos, barcode, colour.

These are attached to the same Extraction object as text fields so the
compliance engine can treat them uniformly, with the same evidence contract.
"""

from __future__ import annotations

import json
import logging

from app.core.config import settings
from app.extraction.field_extractor import Extraction, Field
from app.vision import barcode_detector, colour_analyzer, logo_detector
from app.vision.pdf_parser import RenderedPage

logger = logging.getLogger(__name__)


def attach(extraction: Extraction, pages: list[RenderedPage]) -> None:
    library = logo_detector.LogoLibrary(settings.logo_asset_root)
    names = library.names()

    extraction.fields["vision_logo_library"] = Field(
        "vision_logo_library",
        "configured" if names else "not_configured",
        ", ".join(names) if names else None,
        None,
        1.0,
        pages[0].page_number if pages else 1,
        meta={"templates": names},
    )

    for page in pages:
        # Barcode
        for result in barcode_detector.decode(page.png):
            if not result.text:
                continue
            extraction.fields["barcode"] = Field(
                "barcode",
                result.text,
                f"{result.format}: {result.text}",
                result.bbox,
                0.95,
                page.page_number,
                meta={"format": result.format},
            )
            break

        # Dominant colours
        colours = colour_analyzer.dominant_colours(page.png)
        extraction.fields["dominant_colours"] = Field(
            "dominant_colours",
            json.dumps(colours),
            ", ".join(f"{hex_value} ({share:.0%})" for hex_value, share in colours),
            None,
            0.9,
            page.page_number,
            meta={"colours": colours},
        )

        # Logos
        if names:
            for match in logo_detector.detect(page.png, library):
                extraction.fields[f"logo:{match.name}"] = Field(
                    f"logo:{match.name}",
                    "detected",
                    f"{match.name} (score {match.score})",
                    match.bbox,
                    match.score,
                    page.page_number,
                    meta={"score": match.score},
                )
