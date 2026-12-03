import io

import numpy as np
from PIL import Image

from app.vision import image_processor, pdf_parser


def _png(width: int, height: int, noise: bool = True) -> bytes:
    rng = np.random.default_rng(0)
    if noise:
        array = rng.integers(0, 255, (height, width, 3), dtype=np.uint8)
    else:
        array = np.full((height, width, 3), 128, dtype=np.uint8)
    buffer = io.BytesIO()
    Image.fromarray(array).save(buffer, format="PNG")
    return buffer.getvalue()


def test_quality_flags_low_resolution():
    report = image_processor.assess(_png(400, 300))
    assert report.width_px == 400
    assert any("resolution" in w.lower() for w in report.warnings)


def test_quality_flags_flat_image():
    report = image_processor.assess(_png(1600, 1200, noise=False))
    assert any("contrast" in w.lower() for w in report.warnings)


def test_quality_accepts_detailed_image():
    report = image_processor.assess(_png(1600, 1200, noise=True))
    assert report.is_usable is True


def test_render_image_wraps_single_page():
    page = pdf_parser.render_image(_png(800, 600))
    assert page.page_number == 1
    assert page.width_px == 800
    assert page.native_text is None


def test_render_pdf_extracts_native_text(pdf_bytes):
    pages = pdf_parser.render_pdf(pdf_bytes, dpi=150)
    assert len(pages) == 1
    assert "NET QUANTITY" in pages[0].native_text_plain
    assert pages[0].spans
    assert pages[0].spans[0].size_pt > 0
    assert pages[0].width_px > 0


def test_page_size_mm(pdf_bytes):
    sizes = pdf_parser.page_size_mm(pdf_bytes)
    assert len(sizes) == 1
    width_mm, height_mm = sizes[0]
    assert 200 < width_mm < 220
    assert 290 < height_mm < 300
