import uuid

import pymupdf

from app.models.product import Product, ProductSpecification


def _pdf_with_fields() -> bytes:
    doc = pymupdf.open()
    page = doc.new_page(width=400, height=400)
    page.insert_text((40, 60), "250g", fontsize=12)
    page.insert_text((40, 100), "INGREDIENTS: Oats, Honey", fontsize=8)
    page.insert_text((40, 130), "ALLERGEN INFORMATION: Contains oats", fontsize=8)
    data = doc.tobytes()
    doc.close()
    return data


def _linked_product(session_factory) -> tuple[uuid.UUID, uuid.UUID]:
    with session_factory() as db:
        product = Product(
            name="Granola Berry Crunch",
            brand="Dancing Fish",
            category="food",
            jurisdiction="US",
        )
        db.add(product)
        db.flush()
        spec = ProductSpecification(
            product_id=product.id,
            version=1,
            data={
                "product_name": "Granola Berry Crunch",
                "brand": "Dancing Fish",
                "net_quantity": "250 g",
                "ingredients": "INGREDIENTS: Oats, Honey",
                "allergens": "ALLERGEN INFORMATION: Contains oats",
            },
            status="approved",
            content_hash="spec-hash",
        )
        db.add(spec)
        db.commit()
        return product.id, spec.id


def test_compare_without_spec_is_not_linked(client, pdf_bytes):
    artwork = client.post(
        "/api/artwork/upload",
        files={"file": ("label.pdf", pdf_bytes, "application/pdf")},
    ).json()
    run = client.post(f"/api/analysis/{artwork['id']}/run", json={}).json()

    compare = client.get(f"/api/analysis/{run['id']}/compare").json()
    assert compare["linked"] is False
    assert compare["items"][0]["status"] == "not_linked"


def test_compare_and_report(client, session_factory):
    product_id, spec_id = _linked_product(session_factory)
    pdf = _pdf_with_fields()

    artwork = client.post(
        "/api/artwork/upload",
        files={"file": ("label.pdf", pdf, "application/pdf")},
        data={"category": "food", "jurisdiction": "US", "product_id": str(product_id)},
    ).json()
    run = client.post(
        f"/api/analysis/{artwork['id']}/run", json={"spec_id": str(spec_id)}
    ).json()

    compare = client.get(f"/api/analysis/{run['id']}/compare").json()
    assert compare["linked"] is True
    rows = {row["field"]: row for row in compare["items"]}
    assert rows["net_quantity"]["status"] == "match"
    assert rows["net_quantity"]["expected"] == "250 g"
    assert rows["ingredients"]["status"] == "match"
    assert rows["allergens"]["status"] == "match"
    assert rows["product_name"]["status"] == "missing"

    generated = client.post(f"/api/reports/{run['id']}/generate")
    assert generated.status_code == 201, generated.text
    body = generated.json()
    assert body["format"] == "pdf"
    assert body["download_url"] == f"/api/reports/{run['id']}/download"

    download = client.get(f"/api/reports/{run['id']}/download")
    assert download.status_code == 200
    assert download.headers["content-type"] == "application/pdf"
    assert download.content.startswith(b"%PDF")
    assert len(download.content) < 5_000_000


def test_report_requires_a_completed_run(client):
    response = client.post(
        "/api/reports/00000000-0000-0000-0000-000000000000/generate"
    )
    assert response.status_code == 404


def test_report_missing_before_generation(client, pdf_bytes):
    artwork = client.post(
        "/api/artwork/upload",
        files={"file": ("label.pdf", pdf_bytes, "application/pdf")},
    ).json()
    run = client.post(f"/api/analysis/{artwork['id']}/run", json={}).json()

    response = client.get(f"/api/reports/{run['id']}")
    assert response.status_code == 404
