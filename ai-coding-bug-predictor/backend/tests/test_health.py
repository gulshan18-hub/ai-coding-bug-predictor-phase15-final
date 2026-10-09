"""Tests for the health and root endpoints."""


def test_health_returns_ok(client):
    response = client.get("/api/health")
    assert response.status_code == 200

    body = response.json()
    assert body["status"] == "ok"
    assert "timestamp" in body


def test_root_endpoint_responds(client):
    response = client.get("/")
    assert response.status_code == 200
    assert "message" in response.json()
