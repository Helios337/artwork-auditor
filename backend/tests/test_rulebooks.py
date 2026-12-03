def _upload(client, pdf_bytes):
    return client.post(
        "/api/rulebooks/upload",
        files={"file": ("fssai.pdf", pdf_bytes, "application/pdf")},
        data={"title": "FSSAI Labelling", "jurisdiction": "IN", "product_category": "food"},
    )


def _rule(code: str, **overrides) -> dict:
    payload = {
        "code": code,
        "category": "mandatory_declaration",
        "requirement": "Net quantity must be declared.",
        "source_document": "Legal Metrology (Packaged Commodities) Rules 2011",
        "source_page": "12",
        "jurisdiction": "IN",
        "product_category": "food",
        "severity": "high",
        "validation_method": "deterministic",
        "params": {"field": "net_quantity"},
    }
    payload.update(overrides)
    return payload


def test_upload_rulebook(client, pdf_bytes):
    response = _upload(client, pdf_bytes)
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["status"] == "draft"
    assert body["rule_count"] == 0


def test_add_rules_and_approve(client, pdf_bytes):
    rulebook = _upload(client, pdf_bytes).json()

    created = client.post(
        f"/api/rulebooks/{rulebook['id']}/rules", json=_rule("LM-NETQTY-001")
    )
    assert created.status_code == 201, created.text
    assert created.json()["approval_status"] == "draft"

    approved = client.post(f"/api/rulebooks/{rulebook['id']}/approve")
    assert approved.status_code == 200
    assert approved.json()["status"] == "approved"
    assert approved.json()["rule_count"] == 1

    detail = client.get(f"/api/rulebooks/{rulebook['id']}").json()
    assert detail["rules"][0]["approval_status"] == "approved"


def test_cannot_add_rule_to_approved_rulebook(client, pdf_bytes):
    rulebook = _upload(client, pdf_bytes).json()
    client.post(f"/api/rulebooks/{rulebook['id']}/rules", json=_rule("LM-001"))
    client.post(f"/api/rulebooks/{rulebook['id']}/approve")

    response = client.post(
        f"/api/rulebooks/{rulebook['id']}/rules", json=_rule("LM-002")
    )
    assert response.status_code == 422


def test_cannot_approve_empty_rulebook(client, pdf_bytes):
    rulebook = _upload(client, pdf_bytes).json()
    response = client.post(f"/api/rulebooks/{rulebook['id']}/approve")
    assert response.status_code == 422


def test_rulebook_rejects_non_pdf(client):
    response = client.post(
        "/api/rulebooks/upload",
        files={"file": ("rules.png", b"\x89PNG\r\n\x1a\n" + b"0" * 32, "image/png")},
        data={"title": "X", "jurisdiction": "IN"},
    )
    assert response.status_code == 422


def test_bulk_import_rules(client, pdf_bytes):
    rulebook = _upload(client, pdf_bytes).json()
    response = client.post(
        f"/api/rulebooks/{rulebook['id']}/rules/bulk",
        json={"rules": [_rule("LM-001"), _rule("LM-002"), _rule("LM-003")]},
    )
    assert response.status_code == 201, response.text
    assert len(response.json()) == 3

    detail = client.get(f"/api/rulebooks/{rulebook['id']}").json()
    assert detail["rule_count"] == 3
    assert all(rule["approval_status"] == "draft" for rule in detail["rules"])
