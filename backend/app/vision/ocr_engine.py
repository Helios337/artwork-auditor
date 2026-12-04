"""Text recognition for artwork without a native text layer.

PaddleOCR is the default engine. It runs on CPU, which is enough for packaging
copy. Every word keeps a pixel-space bounding box and its recognition
confidence, so OCR findings cite the same evidence contract as native text.

Typographic measurements are never derived from OCR: a photograph has no known
scale, so `size_pt` is 0 and the font-size validator routes to review.
"""

from __future__ import annotations

import io
import logging
from dataclasses import dataclass
from typing import Any, Protocol

import numpy as np
from PIL import Image

from app.core.config import settings

logger = logging.getLogger(__name__)

# Large print PDFs are downscaled before recognition; boxes are scaled back.
MAX_OCR_EDGE = 2000


@dataclass
class OcrWord:
    text: str
    bbox: tuple[float, float, float, float]
    confidence: float


@dataclass
class OcrResult:
    words: list[OcrWord]
    full_text: str
    mean_confidence: float
    engine: str

    @property
    def is_empty(self) -> bool:
        return not self.words


class OcrEngine(Protocol):
    name: str

    def recognize(self, png: bytes) -> OcrResult: ...


class NullOcrEngine:
    name = "none"

    def recognize(self, png: bytes) -> OcrResult:
        return OcrResult([], "", 0.0, self.name)


class FakeOcrEngine:
    """Test double. Returns a fixed result and counts calls."""

    name = "fake"

    def __init__(self, result: OcrResult | None = None):
        self.result = result or OcrResult([], "", 0.0, self.name)
        self.calls = 0

    def recognize(self, png: bytes) -> OcrResult:
        self.calls += 1
        return self.result


def _prepare(png: bytes) -> tuple[np.ndarray, float]:
    with Image.open(io.BytesIO(png)) as image:
        image = image.convert("RGB")
        longest = max(image.size)
        scale = 1.0
        if longest > MAX_OCR_EDGE:
            scale = MAX_OCR_EDGE / longest
            image = image.resize(
                (int(image.width * scale), int(image.height * scale)), Image.LANCZOS
            )
        return np.asarray(image), scale


def _poly_bbox(poly: Any) -> tuple[float, float, float, float]:
    xs = [float(point[0]) for point in poly]
    ys = [float(point[1]) for point in poly]
    return min(xs), min(ys), max(xs), max(ys)


def _words_from_v3(payload: dict[str, Any]) -> list[OcrWord]:
    texts = payload.get("rec_texts") or []
    polys = payload.get("rec_polys") or payload.get("dt_polys") or []
    scores = payload.get("rec_scores") or []
    words: list[OcrWord] = []
    for text, poly, score in zip(texts, polys, scores, strict=False):
        if not text or not str(text).strip() or poly is None:
            continue
        words.append(OcrWord(str(text).strip(), _poly_bbox(poly), float(score)))
    return words


def _words_from_v2(raw: Any) -> list[OcrWord]:
    words: list[OcrWord] = []
    if not raw:
        return words
    lines = raw[0] if isinstance(raw[0], list) else raw
    for item in lines or []:
        try:
            box, (text, score) = item
        except (TypeError, ValueError):
            continue
        if text and str(text).strip():
            words.append(OcrWord(str(text).strip(), _poly_bbox(box), float(score)))
    return words


class PaddleOcrEngine:
    name = "paddle"

    def __init__(self, lang: str = "en"):
        self.lang = lang
        self._ocr = None

    def _load(self):
        if self._ocr is None:
            from paddleocr import PaddleOCR

            self._ocr = PaddleOCR(
                lang=self.lang,
                use_doc_orientation_classify=False,
                use_doc_unwarping=False,
                use_textline_orientation=False,
            )
        return self._ocr

    def recognize(self, png: bytes) -> OcrResult:
        array, scale = _prepare(png)
        ocr = self._load()
        try:
            results = ocr.predict(array)
        except AttributeError:  # PaddleOCR 2.x
            results = ocr.ocr(array, cls=False)

        words: list[OcrWord] = []
        for result in results or []:
            payload = getattr(result, "json", None)
            if isinstance(payload, dict):
                payload = payload.get("res", payload)
            elif isinstance(result, dict):
                payload = result.get("res", result)
            if isinstance(payload, dict) and "rec_texts" in payload:
                words.extend(_words_from_v3(payload))
            else:
                words.extend(_words_from_v2(result))

        if scale != 1.0:
            words = [
                OcrWord(
                    word.text,
                    tuple(value / scale for value in word.bbox),
                    word.confidence,
                )
                for word in words
            ]

        full_text = " ".join(word.text for word in words)
        mean = (
            round(sum(word.confidence for word in words) / len(words), 4)
            if words
            else 0.0
        )
        return OcrResult(words, full_text, mean, self.name)


_engine: OcrEngine | None = None


def get_ocr_engine() -> OcrEngine:
    global _engine
    if _engine is None:
        if settings.ocr_engine == "fake":
            _engine = FakeOcrEngine()
        elif settings.ocr_engine == "paddle":
            try:
                import paddleocr  # noqa: F401

                _engine = PaddleOcrEngine(settings.ocr_lang)
            except Exception:
                logger.warning("PaddleOCR is not available; OCR is disabled")
                _engine = NullOcrEngine()
        else:
            _engine = NullOcrEngine()
    return _engine


def reset_ocr_engine() -> None:
    """Test hook."""
    global _engine
    _engine = None


def status() -> str:
    return "configured" if get_ocr_engine().name != "none" else "disabled"
