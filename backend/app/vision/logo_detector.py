"""Logo detection against a curated asset library.

No assets ship with the repo. Drop PNG/JPG templates into
`var/brand_assets/logos/<name>.png` and they become available as `<name>`.
Until then, logo rules route to human review rather than guessing.
"""

from __future__ import annotations

import io
import logging
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

from app.core.config import settings

logger = logging.getLogger(__name__)

SCALES = (0.5, 0.75, 1.0, 1.25, 1.5, 2.0)


@dataclass
class LogoMatch:
    name: str
    score: float
    bbox: dict[str, float]


class LogoLibrary:
    def __init__(self, root: Path | None = None):
        self.root = Path(root or settings.logo_asset_root)

    def names(self) -> list[str]:
        if not self.root.is_dir():
            return []
        return sorted(
            path.stem
            for path in self.root.iterdir()
            if path.suffix.lower() in {".png", ".jpg", ".jpeg"}
        )

    def load(self, name: str) -> np.ndarray | None:
        for suffix in (".png", ".jpg", ".jpeg"):
            path = self.root / f"{name}{suffix}"
            if path.is_file():
                with Image.open(path) as image:
                    return np.asarray(image.convert("L"))
        return None


def _to_gray(png: bytes) -> np.ndarray:
    with Image.open(io.BytesIO(png)) as image:
        return np.asarray(image.convert("L"))


def detect(
    png: bytes,
    library: LogoLibrary,
    *,
    threshold: float = 0.72,
) -> list[LogoMatch]:
    page = _to_gray(png)
    matches: list[LogoMatch] = []

    for name in library.names():
        template = library.load(name)
        if template is None:
            continue
        best: tuple[float, tuple[int, int, int, int]] | None = None
        for scale in SCALES:
            height = int(template.shape[0] * scale)
            width = int(template.shape[1] * scale)
            if height < 8 or width < 8 or height >= page.shape[0] or width >= page.shape[1]:
                continue
            resized = cv2.resize(template, (width, height), interpolation=cv2.INTER_AREA)
            result = cv2.matchTemplate(page, resized, cv2.TM_CCOEFF_NORMED)
            _, max_val, _, max_loc = cv2.minMaxLoc(result)
            if best is None or max_val > best[0]:
                best = (float(max_val), (max_loc[0], max_loc[1], width, height))

        if best and best[0] >= threshold:
            x, y, w, h = best[1]
            matches.append(
                LogoMatch(
                    name=name,
                    score=round(best[0], 3),
                    bbox={"x0": float(x), "y0": float(y), "x1": float(x + w), "y1": float(y + h)},
                )
            )

    return matches
