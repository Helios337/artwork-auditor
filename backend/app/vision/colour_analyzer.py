"""Dominant colour extraction and CIELAB comparison.

Colour checks are only meaningful on large flat regions. We report the dominant
palette of the rendered page and compare in CIELAB, which is closer to human
perception than RGB distance.
"""

from __future__ import annotations

import io
import math

from PIL import Image


def dominant_colours(png: bytes, k: int = 6) -> list[tuple[str, float]]:
    with Image.open(io.BytesIO(png)) as image:
        rgb = image.convert("RGB")
        # Downscale for speed; colour regions survive this.
        rgb.thumbnail((320, 320))
        quantised = rgb.quantize(colors=k, method=Image.Quantize.MEDIANCUT)
        palette = quantised.getpalette() or []
        counts = quantised.getcolors() or []
        total = sum(count for count, _ in counts) or 1

    colours: list[tuple[str, float]] = []
    for count, index in sorted(counts, reverse=True):
        r, g, b = palette[index * 3 : index * 3 + 3]
        colours.append((f"#{r:02x}{g:02x}{b:02x}", round(count / total, 4)))
    return colours


def hex_to_rgb(value: str) -> tuple[int, int, int]:
    value = value.lstrip("#")
    return int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16)


def _linear(channel: float) -> float:
    channel /= 255.0
    return channel / 12.92 if channel <= 0.04045 else ((channel + 0.055) / 1.055) ** 2.4


def rgb_to_lab(rgb: tuple[int, int, int]) -> tuple[float, float, float]:
    r, g, b = (_linear(c) for c in rgb)
    x = (r * 0.4124 + g * 0.3576 + b * 0.1805) / 0.95047
    y = (r * 0.2126 + g * 0.7152 + b * 0.0722) / 1.00000
    z = (r * 0.0193 + g * 0.1192 + b * 0.9505) / 1.08883

    def f(t: float) -> float:
        return t ** (1 / 3) if t > 0.008856 else 7.787 * t + 16 / 116

    fx, fy, fz = f(x), f(y), f(z)
    return 116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz)


def delta_e(hex_a: str, hex_b: str) -> float:
    lab_a = rgb_to_lab(hex_to_rgb(hex_a))
    lab_b = rgb_to_lab(hex_to_rgb(hex_b))
    return math.sqrt(sum((a - b) ** 2 for a, b in zip(lab_a, lab_b, strict=False)))


def closest(colours: list[tuple[str, float]], target: str) -> tuple[str, float, float]:
    """Return (hex, share, delta_e) for the palette entry closest to target."""
    best = ("", 0.0, float("inf"))
    for value, share in colours:
        distance = delta_e(value, target)
        if distance < best[2]:
            best = (value, share, distance)
    return best
