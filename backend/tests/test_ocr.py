import io

import numpy as np
from PIL import Image

from app.vision import ocr_engine
from app.vision.ocr_engine import OcrResult, OcrWord, _words_from_v3


def _png(width: int = 1200, height: int = 900) -> bytes:
    rng = np.random.default_rng(2)
    array = rng.integers(0, 255, (height, width, 3), dtype=np.uint8)
    buffer = io.BytesIO()
    Image.fromarray(array).save(buffer, format="PNG")
    return buffer.getvalue()


def _fake_result() -> OcrResult:
    words = [
        OcrWord("INGREDIENTS:", (20, 20, 120, 40), 0.95),
        OcrWord("Oats, Honey", (130, 20, 260, 40), 0.95),
        OcrWord("ALLERGEN INFORMATION: Contains oats", (20, 60, 340, 80), 0.95),
        OcrWord("250g", (20, 100, 80, 120), 0.95),
    ]
    full = " ".join(word.text for word in words)
    return OcrResult(words, full, 0.95, "fake")


def test_normalises_v3_payload():
    payload = {
        "rec_texts": ["NET WT 250 g", "INGREDIENTS: Oats"],
        "rec_scores": [0.98, 0.91],
        "rec_polys": [
            [[10, 10], [200, 10], [200, 30], [10, 30]],
            [[10, 40], [300, 40], [300, 60], [10, 60]],
        ],
    }
    words = _words_from_v3(payload)
    assert [word.text for word in words] == ["NET WT 250 g", "INGREDIENTS: Oats"]
    assert words[0].bbox == (10.0, 10.0, 200.0, 30.0)
    assert words[1].confidence == 0.91


def test_native_text_skips_ocr(client, pdf_bytes, monkeypatch):
    fake = ocr_engine.FakeOcrEngine(_fake_result())
    monkeypatch.setattr(ocr_engine, "get_ocr_engine", lambda: fake)

    artwork = client.post(
        "/api/artwork/upload",
        files={"file": ("label.pdf", pdf_bytes, "application/pdf")},
    ).json()
    client.post(f"/api/analysis/{artwork['id']}/run", json={})

    assert fake.calls == 0


def test_raster_artwork_uses_ocr(client, monkeypatch):
    fake = ocr_engine.FakeOcrEngine(_fake_result())
    monkeypatch.setattr(ocr_engine, "get_ocr_engine", lambda: fake)

    artwork = client.post(
        "/api/artwork/upload",
        files={"file": ("label.png", _png(), "image/png")},
    ).json()
    run = client.post(f"/api/analysis/{artwork['id']}/run", json={}).json()

    assert fake.calls == 1

    detail = client.get(f"/api/analysis/{run['id']}").json()
    assert detail["status"] == "succeeded"

    findings = client.get(f"/api/findings/{run['id']}").json()
    codes = {item["code"] for item in findings["items"]}
    assert "SYS-NO-TEXT" not in codes

    names = {field["field_name"] for field in detail["fields"]}
    assert "ingredients" in names
    assert "allergens" in names
    assert "net_quantity" in names


def test_ocr_never_claims_a_font_size(client, monkeypatch):
    fake = ocr_engine.FakeOcrEngine(_fake_result())
    monkeypatch.setattr(ocr_engine, "get_ocr_engine", lambda: fake)

    artwork = client.post(
        "/api/artwork/upload",
        files={"file": ("label.png", _png(), "image/png")},
    ).json()
    run = client.post(f"/api/analysis/{artwork['id']}/run", json={}).json()
    detail = client.get(f"/api/analysis/{run['id']}").json()

    quantity = next(f for f in detail["fields"] if f["field_name"] == "net_quantity")
    assert quantity["value"] == "250g"
    assert quantity["source"] == "ocr"


def test_ocr_spans_carry_no_physical_size():
    from app.extraction.field_extractor import extract
    from app.vision.pdf_parser import RenderedPage, TextSpan

    page = RenderedPage(
        page_number=1,
        width_px=1000,
        height_px=1000,
        dpi=0,
        png=b"",
        is_ocr=True,
        spans=[TextSpan("250g", (10, 10, 80, 30), "", 0.0, 0, 0)],
        native_text_plain="250g",
    )
    extraction = extract([page])
    quantity = extraction.fields["net_quantity"]
    assert quantity.value == "250g"
    assert "size_mm" not in quantity.meta
    assert quantity.meta["source"] == "ocr"


def test_ocr_empty_triggers_the_guard(client, monkeypatch):
    fake = ocr_engine.FakeOcrEngine(OcrResult([], "", 0.0, "fake"))
    monkeypatch.setattr(ocr_engine, "get_ocr_engine", lambda: fake)

    artwork = client.post(
        "/api/artwork/upload",
        files={"file": ("label.png", _png(), "image/png")},
    ).json()
    run = client.post(f"/api/analysis/{artwork['id']}/run", json={}).json()
    findings = client.get(f"/api/findings/{run['id']}").json()

    assert [item["code"] for item in findings["items"]] == ["SYS-NO-TEXT"]
    assert "OCR" in findings["items"][0]["description"]


def test_ocr_text_failures_route_to_review(client, monkeypatch, pdf_bytes):
    """A real violation read from OCR is never a confirmed FAIL."""
    fake = ocr_engine.FakeOcrEngine(_fake_result())
    monkeypatch.setattr(ocr_engine, "get_ocr_engine", lambda: fake)

    rulebook = client.post(
        "/api/rulebooks/upload",
        files={"file": ("rules.pdf", pdf_bytes, "application/pdf")},
        data={"title": "OCR policy", "jurisdiction": "US", "product_category": "food"},
    ).json()
    client.post(
        f"/api/rulebooks/{rulebook['id']}/rules",
        json={
            "code": "OCR-TEST-001",
            "category": "mandatory_declaration",
            "requirement": "Net quantity must carry a Net Wt qualifier.",
            "source_document": "Test",
            "jurisdiction": "US",
            "product_category": "food",
            "severity": "critical",
            "validation_method": "deterministic",
            "params": {"validator": "net_quantity_qualifier"},
        },
    )
    client.post(f"/api/rulebooks/{rulebook['id']}/approve")

    artwork = client.post(
        "/api/artwork/upload",
        files={"file": ("label.png", _png(), "image/png")},
    ).json()
    run = client.post(f"/api/analysis/{artwork['id']}/run", json={}).json()
    findings = client.get(f"/api/findings/{run['id']}").json()

    assert len(findings["items"]) == 1
    item = findings["items"][0]
    assert item["status"] == "needs_review"
    assert "Read from OCR" in item["description"]
    assert findings["verdict"] == "needs_review"
