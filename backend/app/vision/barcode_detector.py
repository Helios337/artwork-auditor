"""Barcode decoding. Real decode, not OCR."""

from __future__ import annotations

import io
import logging
from dataclasses import dataclass

from PIL import Image

logger = logging.getLogger(__name__)


@dataclass
class BarcodeResult:
    text: str
    format: str
    bbox: dict[str, float] | None


def decode(png: bytes) -> list[BarcodeResult]:
    try:
        import zxingcpp
    except ImportError:
        logger.warning("zxing-cpp not installed; barcode decoding skipped")
        return []

    with Image.open(io.BytesIO(png)) as image:
        results = zxingcpp.read_barcodes(image.convert("RGB"))

    decoded: list[BarcodeResult] = []
    for result in results:
        bbox = None
        position = getattr(result, "position", None)
        if position is not None:
            points = [
                getattr(position, attr)
                for attr in ("top_left", "top_right", "bottom_right", "bottom_left")
                if hasattr(position, attr)
            ]
            if points:
                bbox = {
                    "x0": float(min(p.x for p in points)),
                    "y0": float(min(p.y for p in points)),
                    "x1": float(max(p.x for p in points)),
                    "y1": float(max(p.y for p in points)),
                }
        decoded.append(
            BarcodeResult(
                text=getattr(result, "text", "") or "",
                format=str(getattr(result, "format", "")),
                bbox=bbox,
            )
        )
    return decoded
