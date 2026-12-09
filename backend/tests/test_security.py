"""Security regression tests for request validation and API throttling."""

from fastapi.testclient import TestClient

import app.security as security
from app.main import app


def test_api_responses_include_security_headers() -> None:
    with TestClient(app) as client:
        response = client.get("/api/health")

    assert response.status_code == 200
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["cache-control"] == "no-store"
    assert "frame-ancestors 'none'" in response.headers["content-security-policy"]


def test_global_rate_limit_returns_429_and_writes_audit_record(monkeypatch) -> None:
    monkeypatch.setattr(
        security,
        "RATE_LIMITS",
        {
            "global": (1, 60),
            "write": (1, 60),
            "incident": (1, 60),
            "weather": (1, 60),
        },
    )

    with TestClient(app) as client:
        first = client.get("/api/health")
        second = client.get("/api/health")

    assert first.status_code == 200
    assert second.status_code == 429
    assert int(second.headers["retry-after"]) >= 1

    with security.connect() as connection:
        audit_record = connection.execute(
            "SELECT COUNT(*) AS total FROM audit_log WHERE action = ?",
            ("RATE_LIMITED",),
        ).fetchone()

    assert audit_record["total"] == 1


def test_oversized_request_body_is_rejected() -> None:
    payload = {
        "description": "x" * (70 * 1024),
        "latitude": 16.5062,
        "longitude": 80.6480,
    }

    with TestClient(app) as client:
        response = client.post("/api/incidents", json=payload)

    assert response.status_code == 413


def test_mutating_request_requires_json_content_type() -> None:
    with TestClient(app) as client:
        response = client.post(
            "/api/incidents",
            content="not-json",
            headers={"content-type": "text/plain"},
        )

    assert response.status_code == 415


def test_unknown_fields_are_rejected() -> None:
    with TestClient(app) as client:
        response = client.post(
            "/api/incidents",
            json={
                "description": "Flooding reported in the district.",
                "latitude": 16.5062,
                "longitude": 80.6480,
                "admin": True,
            },
        )

    assert response.status_code == 422


def test_unknown_incident_category_is_rejected() -> None:
    with TestClient(app) as client:
        response = client.post(
            "/api/incidents",
            json={
                "description": "Flooding reported in the district.",
                "latitude": 16.5062,
                "longitude": 80.6480,
                "category": "SELECT * FROM incidents",
            },
        )

    assert response.status_code == 422


def test_sql_like_path_input_does_not_bypass_parameterized_lookup() -> None:
    with TestClient(app) as client:
        response = client.get("/api/incidents/DEMO-001%27%20OR%20%271%27%3D%271")

    assert response.status_code == 404
