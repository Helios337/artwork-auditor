import io
from pathlib import Path

import numpy as np
from PIL import Image

from app.vision import barcode_detector, colour_analyzer, logo_detector
from app.vision.pdf_parser import render_pdf

REAL = Path(__file__).resolve().parents[2] / "samples" / "real"


def _page_png():
    pages = render_pdf((REAL / "dancingfish_carton.pdf").read_bytes(), dpi=200)
    return pages[0].png


def test_barcode_decodes_real_carton():
    results = barcode_detector.decode(_page_png())
    assert results
    assert results[0].text == "0120000000036"
    assert results[0].bbox is not None


def test_dominant_colours_include_brand_purple():
    colours = colour_analyzer.dominant_colours(_page_png(), k=8)
    hexes = [value for value, _ in colours]
    assert "#5e3991" in hexes
    assert colours[0][1] > 0.1


def test_delta_e_identical_is_zero():
    assert colour_analyzer.delta_e("#5e3991", "#5e3991") == 0.0


def test_delta_e_black_vs_white_is_large():
    assert colour_analyzer.delta_e("#000000", "#ffffff") > 50


def test_closest_returns_nearest_palette_entry():
    palette = [("#ffffff", 0.5), ("#5e3991", 0.3), ("#000000", 0.2)]
    hex_value, share, distance = colour_analyzer.closest(palette, "#5e3991")
    assert hex_value == "#5e3991"
    assert share == 0.3
    assert distance == 0.0


def test_logo_library_is_empty_without_assets(tmp_path):
    library = logo_detector.LogoLibrary(tmp_path)
    assert library.names() == []


def test_logo_detection_finds_planted_template(tmp_path):
    rng = np.random.default_rng(0)
    template = (rng.random((40, 40)) * 255).astype(np.uint8)
    Image.fromarray(template).save(tmp_path / "mark.png")

    page = np.full((300, 300), 255, dtype=np.uint8)
    page[100:140, 120:160] = template
    buffer = io.BytesIO()
    Image.fromarray(page).save(buffer, format="PNG")

    library = logo_detector.LogoLibrary(tmp_path)
    matches = logo_detector.detect(buffer.getvalue(), library, threshold=0.7)
    assert matches
    assert matches[0].name == "mark"
    assert matches[0].bbox["x0"] == 120
    assert matches[0].bbox["y0"] == 100
