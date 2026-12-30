from fastapi.testclient import TestClient

from app.main import create_app
from tests.test_sources_analytics import sample_snapshot


def test_health_metrics_and_security_headers():
    client = TestClient(create_app(snapshot_loader=sample_snapshot))

    live = client.get("/health/live")
    assert live.status_code == 200
    assert live.headers["x-frame-options"] == "DENY"
    assert live.headers["x-content-type-options"] == "nosniff"

    ready = client.get("/health/ready")
    assert ready.status_code == 200
    assert ready.json()["status"] == "ready"

    metrics = client.get("/metrics")
    assert metrics.status_code == 200
    assert "platform_http_requests_total" in metrics.text


def test_dashboard_endpoint_validates_days():
    client = TestClient(create_app(snapshot_loader=sample_snapshot))

    ok = client.get("/api/v1/dashboard?days=7")
    assert ok.status_code == 200
    assert len(ok.json()["series"]) == 7

    bad = client.get("/api/v1/dashboard?days=15")
    assert bad.status_code == 422


def test_ask_endpoint_returns_evidence_citations():
    client = TestClient(create_app(snapshot_loader=sample_snapshot))

    res = client.post("/api/v1/ask", json={"question": "How does Zincati handle updates?"})
    assert res.status_code == 200
    body = res.json()
    assert body["mode"] == "evidence_only"
    assert len(body["claims"]) >= 1
    assert len(body["sources"]) >= 1
    assert "Zincati" in body["claims"][0]["text"]