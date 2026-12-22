"""Automated tests for the health endpoint."""

from fastapi.testclient import TestClient

from app.main import app


def test_health_returns_200_and_exact_ok_payload() -> None:
    """GET /api/health must return HTTP 200 and exact JSON {'status': 'ok'}."""
    client = TestClient(app)
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
