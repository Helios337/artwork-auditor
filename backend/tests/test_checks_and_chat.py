import io

import numpy as np
from PIL import Image

from app.models.enums import FindingStatus


def _png(width: int = 1200, height: int = 900) -> bytes:
    rng = np.random.default_rng(1)
    array = rng.integers(0, 255, (height, width, 3), dtype=np.uint8)
    buffer = io.BytesIO()
    Image.fromarray(array).save(buffer, format="PNG")
    return buffer.getvalue()


def _rulebook_with_rules(client, pdf_bytes):
    rulebook = client.post(
        "/api/rulebooks/upload",
        files={"file": ("rules.pdf", pdf_bytes, "application/pdf")},
        data={"title": "Checks test", "jurisdiction": "US", "product_category": "food"},
    ).json()

    client.post(
        f"/api/rulebooks/{rulebook['id']}/rules/bulk",
        json={
            "rules": [
                {
                    "code": "TEST-PASS-001",
                    "category": "marketing_copy",
                    "requirement": "Prohibited terms must not appear.",
                    "source_document": "Test",
                    "jurisdiction": "US",
                    "severity": "medium",
                    "validation_method": "deterministic",
                    "params": {"validator": "prohibited_terms", "terms": ["zzzznotpresent"]},
                },
                {
                    "code": "TEST-FAIL-001",
                    "category": "mandatory_declaration",
                    "requirement": "Ingredient list must be declared.",
                    "source_document": "Test",
                    "jurisdiction": "US",
                    "severity": "critical",
                    "validation_method": "deterministic",
                    "params": {"validator": "field_present", "field": "ingredients"},
                },
            ]
        },
    )
    client.post(f"/api/rulebooks/{rulebook['id']}/approve")
    return rulebook


def test_checks_endpoint_reports_pass_and_fail(client, pdf_bytes):
    _rulebook_with_rules(client, pdf_bytes)
    artwork = client.post(
        "/api/artwork/upload",
        files={"file": ("label.pdf", pdf_bytes, "application/pdf")},
        data={"jurisdiction": "US"},
    ).json()
    run = client.post(f"/api/analysis/{artwork['id']}/run", json={}).json()

    checks = client.get(f"/api/analysis/{run['id']}/checks").json()
    assert checks["summary"]["pass"] == 1
    assert checks["summary"]["fail"] == 1
    by_code = {item["code"]: item for item in checks["items"]}
    assert by_code["TEST-PASS-001"]["status"] == "pass"
    assert by_code["TEST-FAIL-001"]["status"] == "fail"
    assert by_code["TEST-FAIL-001"]["finding_id"] is not None


def test_chat_answers_about_passing_checks(client, pdf_bytes):
    _rulebook_with_rules(client, pdf_bytes)
    artwork = client.post(
        "/api/artwork/upload",
        files={"file": ("label.pdf", pdf_bytes, "application/pdf")},
        data={"jurisdiction": "US"},
    ).json()
    run = client.post(f"/api/analysis/{artwork['id']}/run", json={}).json()

    answer = client.post(
        f"/api/chat/{run['id']}/ask", json={"question": "What passed?"}
    ).json()
    assert "PASS" in answer["answer"]
    assert any(citation["code"] == "TEST-PASS-001" for citation in answer["citations"])


def test_chat_answers_about_a_finding(client, pdf_bytes):
    _rulebook_with_rules(client, pdf_bytes)
    artwork = client.post(
        "/api/artwork/upload",
        files={"file": ("label.pdf", pdf_bytes, "application/pdf")},
        data={"jurisdiction": "US"},
    ).json()
    run = client.post(f"/api/analysis/{artwork['id']}/run", json={}).json()

    answer = client.post(
        f"/api/chat/{run['id']}/ask",
        json={"question": "Why did you flag the ingredient list?"},
    ).json()
    assert "TEST-FAIL-001" in answer["answer"]
    assert answer["citations"][0]["code"] == "TEST-FAIL-001"


def test_no_text_guard_returns_review_not_false_fails(client):
    artwork = client.post(
        "/api/artwork/upload",
        files={"file": ("art.png", _png(), "image/png")},
        data={"jurisdiction": "US"},
    ).json()
    run = client.post(f"/api/analysis/{artwork['id']}/run", json={}).json()

    detail = client.get(f"/api/analysis/{run['id']}").json()
    assert detail["status"] == "succeeded"
    assert detail["verdict"] == "needs_review"

    findings = client.get(f"/api/findings/{run['id']}").json()
    assert [item["code"] for item in findings["items"]] == ["SYS-NO-TEXT"]
    assert findings["items"][0]["status"] == FindingStatus.NEEDS_REVIEW.value


def test_chat_missing_run(client):
    response = client.post(
        "/api/chat/00000000-0000-0000-0000-000000000000/ask",
        json={"question": "hello"},
    )
    assert response.status_code == 404
