import uuid

from app.models.enums import FindingStatus, Severity, Verdict
from app.models.finding import Finding


def _upload_artwork(client, pdf_bytes):
    return client.post(
        "/api/artwork/upload",
        files={"file": ("label.pdf", pdf_bytes, "application/pdf")},
    ).json()


def test_run_renders_pages(client, pdf_bytes):
    artwork = _upload_artwork(client, pdf_bytes)

    response = client.post(f"/api/analysis/{artwork['id']}/run", json={})
    assert response.status_code == 202, response.text
    run = response.json()
    # 202 returns the queued state; the background task runs after the response.
    assert run["status"] == "queued"

    detail = client.get(f"/api/analysis/{run['id']}").json()
    assert detail["status"] == "succeeded"
    assert detail["stage"] == "complete"
    assert detail["verdict"] == "not_applicable"

    artwork_detail = client.get(f"/api/artwork/{artwork['id']}").json()
    assert len(artwork_detail["pages"]) == 1
    page = artwork_detail["pages"][0]
    assert page["width_px"] > 0
    assert page["has_native_text"] is True


def test_run_is_idempotent(client, pdf_bytes):
    artwork = _upload_artwork(client, pdf_bytes)
    first = client.post(f"/api/analysis/{artwork['id']}/run", json={}).json()
    second = client.post(f"/api/analysis/{artwork['id']}/run", json={}).json()
    assert first["id"] == second["id"]


def test_run_missing_artwork(client):
    response = client.post(
        "/api/analysis/00000000-0000-0000-0000-000000000000/run", json={}
    )
    assert response.status_code == 404


def test_page_image_is_served(client, pdf_bytes):
    artwork = _upload_artwork(client, pdf_bytes)
    client.post(f"/api/analysis/{artwork['id']}/run", json={})

    response = client.get(f"/api/artwork/{artwork['id']}/pages/1/image")
    assert response.status_code == 200
    assert response.headers["content-type"] == "image/png"
    assert response.content.startswith(b"\x89PNG")


def test_page_image_missing(client, pdf_bytes):
    artwork = _upload_artwork(client, pdf_bytes)
    response = client.get(f"/api/artwork/{artwork['id']}/pages/9/image")
    assert response.status_code == 404


def test_review_accept_sets_fail_verdict(client, pdf_bytes, session_factory):
    artwork = _upload_artwork(client, pdf_bytes)
    run = client.post(f"/api/analysis/{artwork['id']}/run", json={}).json()

    with session_factory() as db:
        finding = Finding(
            analysis_run_id=uuid.UUID(run["id"]),
            code="LM-NETQTY-001",
            title="Net quantity missing",
            description="No net quantity declaration found on any panel.",
            severity=Severity.HIGH.value,
            confidence=0.95,
            status=FindingStatus.OPEN.value,
        )
        db.add(finding)
        db.commit()
        finding_id = str(finding.id)

    listed = client.get(f"/api/findings/{run['id']}").json()
    assert listed["counts"] == {"open": 1}

    reviewed = client.patch(
        f"/api/findings/{finding_id}/review",
        json={"decision": "accept", "reviewer_email": "qa@example.com"},
    )
    assert reviewed.status_code == 200, reviewed.text
    assert reviewed.json()["status"] == "accepted"

    after = client.get(f"/api/analysis/{run['id']}").json()
    assert after["verdict"] == Verdict.FAIL.value


def test_review_reject_passes(client, pdf_bytes, session_factory):
    artwork = _upload_artwork(client, pdf_bytes)
    run = client.post(f"/api/analysis/{artwork['id']}/run", json={}).json()

    with session_factory() as db:
        finding = Finding(
            analysis_run_id=uuid.UUID(run["id"]),
            code="LM-FONT-001",
            title="Font size below minimum",
            description="Measured 1.2 mm.",
            severity=Severity.LOW.value,
            confidence=0.6,
            status=FindingStatus.NEEDS_REVIEW.value,
        )
        db.add(finding)
        db.commit()
        finding_id = str(finding.id)

    reviewed = client.patch(
        f"/api/findings/{finding_id}/review",
        json={"decision": "reject", "note": "Measurement unreliable on raster"},
    )
    assert reviewed.status_code == 200
    assert reviewed.json()["status"] == "rejected"

    after = client.get(f"/api/analysis/{run['id']}").json()
    assert after["verdict"] == Verdict.PASS.value


def test_review_missing_finding(client):
    response = client.patch(
        "/api/findings/00000000-0000-0000-0000-000000000000/review",
        json={"decision": "accept"},
    )
    assert response.status_code == 404


def test_invalid_decision_rejected(client):
    response = client.patch(
        "/api/findings/00000000-0000-0000-0000-000000000000/review",
        json={"decision": "maybe"},
    )
    assert response.status_code == 422


def test_confirmed_fail_beats_pending_review(client, pdf_bytes, session_factory):
    artwork = _upload_artwork(client, pdf_bytes)
    run = client.post(f"/api/analysis/{artwork['id']}/run", json={}).json()

    with session_factory() as db:
        db.add(
            Finding(
                analysis_run_id=uuid.UUID(run["id"]),
                code="A",
                title="Confirmed",
                description="x",
                severity=Severity.HIGH.value,
                confidence=0.9,
                status=FindingStatus.OPEN.value,
            )
        )
        db.add(
            Finding(
                analysis_run_id=uuid.UUID(run["id"]),
                code="B",
                title="Ambiguous",
                description="y",
                severity=Severity.LOW.value,
                confidence=0.5,
                status=FindingStatus.NEEDS_REVIEW.value,
            )
        )
        db.commit()

    from app.review.human_review import recompute_verdict

    with session_factory() as db:
        assert recompute_verdict(db, uuid.UUID(run["id"])) == Verdict.FAIL.value
