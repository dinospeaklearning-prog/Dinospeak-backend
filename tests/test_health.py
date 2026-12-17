from fastapi.testclient import TestClient

from app.main import app


def test_root_endpoint() -> None:
    client = TestClient(app)
    response = client.get("/")
    assert response.status_code == 200
    payload = response.json()
    assert payload["service"] == "DinoSpeak API"
    assert payload["phase"] == "1-foundation"


def test_health_endpoint_reports_db_state_cleanly(monkeypatch) -> None:
    monkeypatch.setattr(
        "app.api.v1.health.check_database_health",
        lambda: (True, "PostgreSQL connection healthy"),
    )
    client = TestClient(app)
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["database"]["status"] == "connected"


def test_health_endpoint_degraded_when_db_unavailable(monkeypatch) -> None:
    monkeypatch.setattr(
        "app.api.v1.health.check_database_health",
        lambda: (False, "Database unavailable (OperationalError)"),
    )
    client = TestClient(app)
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "degraded"
    assert data["database"]["status"] == "unavailable"


def test_readiness_returns_503_when_db_unavailable(monkeypatch) -> None:
    monkeypatch.setattr(
        "app.api.v1.health.check_database_health",
        lambda: (False, "Database unavailable (OperationalError)"),
    )
    client = TestClient(app)
    response = client.get("/api/v1/health/ready")
    assert response.status_code == 503
    assert response.json()["status"] == "not_ready"


def test_not_found_uses_structured_error_format() -> None:
    client = TestClient(app)
    response = client.get("/api/v1/does-not-exist")
    assert response.status_code == 404
    body = response.json()
    assert body["error"]["code"] == 404
    assert body["error"]["path"] == "/api/v1/does-not-exist"
