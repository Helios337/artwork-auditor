"""Image quality assessment.

Metrics are computed with numpy so the core pipeline has no OpenCV dependency.
OpenCV is added when deskew and perspective correction land.
"""

from __future__ import annotations

import io
from dataclasses import dataclass

import numpy as np
from PIL import Image

# Below these thresholds a human must look at the artwork before trusting OCR.
MIN_SHARPNESS = 60.0
MIN_CONTRAST = 0.12
MIN_SHORT_EDGE_PX = 1000


@dataclass
class QualityReport:
    width_px: int
    height_px: int
    dpi: int | None
    sharpness: float
    contrast: float
    warnings: list[str]

    @property
    def is_usable(self) -> bool:
        return not self.warnings


def _laplacian_variance(gray: np.ndarray) -> float:
    g = gray.astype(np.float32)
    if g.shape[0] < 3 or g.shape[1] < 3:
        return 0.0
    lap = (
        -4.0 * g[1:-1, 1:-1]
        + g[:-2, 1:-1]
        + g[2:, 1:-1]
        + g[1:-1, :-2]
        + g[1:-1, 2:]
    )
    return float(lap.var())


def assess(data: bytes) -> QualityReport:
    with Image.open(io.BytesIO(data)) as image:
        image = image.convert("L")
        gray = np.asarray(image, dtype=np.uint8)
        width, height = image.size
        dpi = image.info.get("dpi")
        dpi_value = int(dpi[0]) if isinstance(dpi, tuple) and dpi else None

    sharpness = _laplacian_variance(gray)
    contrast = float(gray.std() / 255.0)

    warnings: list[str] = []
    if min(width, height) < MIN_SHORT_EDGE_PX:
        warnings.append(
            f"Low resolution ({width}x{height}px). OCR accuracy will be reduced."
        )
    if sharpness < MIN_SHARPNESS:
        warnings.append("Image is blurry. Text recognition may be unreliable.")
    if contrast < MIN_CONTRAST:
        warnings.append("Low contrast. Text may not be separable from the background.")

    return QualityReport(
        width_px=width,
        height_px=height,
        dpi=dpi_value,
        sharpness=round(sharpness, 2),
        contrast=round(contrast, 4),
        warnings=warnings,
    )
