def test_upload_pdf(client, pdf_bytes):
    response = client.post(
        "/api/artwork/upload",
        files={"file": ("label.pdf", pdf_bytes, "application/pdf")},
        data={"category": "food", "jurisdiction": "IN"},
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["content_type"] == "application/pdf"
    assert body["page_count"] == 1
    assert body["category"] == "food"
    assert len(body["content_hash"]) == 64


def test_upload_rejects_unsupported_type(client):
    response = client.post(
        "/api/artwork/upload",
        files={"file": ("notes.txt", b"just some text", "text/plain")},
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_upload_rejects_spoofed_extension(client):
    response = client.post(
        "/api/artwork/upload",
        files={"file": ("fake.pdf", b"not really a pdf", "application/pdf")},
    )
    assert response.status_code == 422


def test_upload_rejects_empty_file(client):
    response = client.post(
        "/api/artwork/upload",
        files={"file": ("empty.pdf", b"", "application/pdf")},
    )
    assert response.status_code == 422


def test_list_and_get_artwork(client, pdf_bytes):
    created = client.post(
        "/api/artwork/upload",
        files={"file": ("label.pdf", pdf_bytes, "application/pdf")},
    ).json()

    listing = client.get("/api/artwork").json()
    assert len(listing) == 1

    detail = client.get(f"/api/artwork/{created['id']}").json()
    assert detail["filename"] == "label.pdf"
    assert detail["pages"] == []


def test_get_missing_artwork(client):
    response = client.get("/api/artwork/00000000-0000-0000-0000-000000000000")
    assert response.status_code == 404
