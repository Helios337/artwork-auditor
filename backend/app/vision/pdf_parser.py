"""PDF parsing: page count, rendering and PDF-native text with font metadata.

Native text is the authoritative source for typography checks. It carries real
font names and sizes in points, which a raster image can never provide.
"""

from __future__ import annotations

import io
from dataclasses import dataclass, field
from typing import Any

import pymupdf  # PyMuPDF


@dataclass
class TextSpan:
    text: str
    bbox: tuple[float, float, float, float]
    font: str
    size_pt: float
    flags: int
    color: int


@dataclass
class RenderedPage:
    page_number: int
    width_px: int
    height_px: int
    dpi: int
    png: bytes
    native_text: dict[str, Any] | None = None
    native_text_plain: str = ""
    spans: list[TextSpan] = field(default_factory=list)
    is_ocr: bool = False
    ocr_text: dict[str, Any] | None = None


def page_count(data: bytes) -> int:
    with pymupdf.open(stream=data, filetype="pdf") as doc:
        return doc.page_count


def _extract_spans(page: pymupdf.Page) -> list[TextSpan]:
    spans: list[TextSpan] = []
    raw = page.get_text("dict")
    for block in raw.get("blocks", []):
        if block.get("type") != 0:
            continue
        for line in block.get("lines", []):
            for span in line.get("spans", []):
                text = span.get("text", "")
                if not text.strip():
                    continue
                spans.append(
                    TextSpan(
                        text=text,
                        bbox=tuple(span.get("bbox", (0, 0, 0, 0))),
                        font=span.get("font", ""),
                        size_pt=float(span.get("size", 0.0)),
                        flags=int(span.get("flags", 0)),
                        color=int(span.get("color", 0)),
                    )
                )
    return spans


def _native_text(page: pymupdf.Page) -> dict | None:
    """JSON-safe text structure. PyMuPDF's raw dict embeds image bytes."""
    raw = page.get_text("dict")
    blocks = []
    for block in raw.get("blocks", []):
        if block.get("type") != 0:
            continue
        lines = []
        for line in block.get("lines", []):
            spans = [
                {
                    "text": span.get("text", ""),
                    "bbox": list(span.get("bbox", (0, 0, 0, 0))),
                    "font": span.get("font", ""),
                    "size": float(span.get("size", 0.0)),
                    "flags": int(span.get("flags", 0)),
                    "color": int(span.get("color", 0)),
                }
                for span in line.get("spans", [])
            ]
            if spans:
                lines.append({"bbox": list(line.get("bbox", (0, 0, 0, 0))), "spans": spans})
        if lines:
            blocks.append({"bbox": list(block.get("bbox", (0, 0, 0, 0))), "lines": lines})
    return {"blocks": blocks} if blocks else None


def render_pdf(data: bytes, dpi: int = 200) -> list[RenderedPage]:
    """Render every page to PNG and capture native text where present."""
    pages: list[RenderedPage] = []
    zoom = dpi / 72.0
    matrix = pymupdf.Matrix(zoom, zoom)

    with pymupdf.open(stream=data, filetype="pdf") as doc:
        for index, page in enumerate(doc, start=1):
            pix = page.get_pixmap(matrix=matrix, alpha=False)
            png = pix.tobytes("png")
            spans = _extract_spans(page)
            plain = "\n".join(s.text for s in spans).strip()
            pages.append(
                RenderedPage(
                    page_number=index,
                    width_px=pix.width,
                    height_px=pix.height,
                    dpi=dpi,
                    png=png,
                    native_text=_native_text(page) if spans else None,
                    native_text_plain=plain,
                    spans=spans,
                )
            )
    return pages


def page_size_mm(data: bytes) -> list[tuple[float, float]]:
    """Physical page size in millimetres, used to convert points to mm."""
    sizes: list[tuple[float, float]] = []
    with pymupdf.open(stream=data, filetype="pdf") as doc:
        for page in doc:
            rect = page.rect
            sizes.append((rect.width * 25.4 / 72.0, rect.height * 25.4 / 72.0))
    return sizes


def render_image(data: bytes, dpi: int | None = None) -> RenderedPage:
    """Wrap a raster image as a single page. No native text exists."""
    from PIL import Image

    with Image.open(io.BytesIO(data)) as image:
        image = image.convert("RGB")
        buffer = io.BytesIO()
        image.save(buffer, format="PNG")
        return RenderedPage(
            page_number=1,
            width_px=image.width,
            height_px=image.height,
            dpi=dpi or 0,
            png=buffer.getvalue(),
            native_text=None,
            native_text_plain="",
        )


def attach_ocr_spans(page: RenderedPage, words: list[Any], full_text: str) -> None:
    """Replace empty spans with OCR words so extraction sees normal text."""
    page.spans = [
        TextSpan(
            text=word.text,
            bbox=word.bbox,
            font="",
            size_pt=0.0,
            flags=0,
            color=0,
        )
        for word in words
    ]
    page.native_text_plain = full_text
    page.is_ocr = True
