from uuid import UUID

import pytest
from pydantic import ValidationError

from app.schemas.health import Health


def test_root(client):
    result = client.get("/")
    assert result.status_code == 200
    assert result.json() == {
        "application": "MediVault AI",
        "version": "0.1.0",
        "status": "running",
    }


def test_health(client):
    result = client.get("/api/v1/health")
    assert result.status_code == 200
    assert result.json() == {
        "status": "healthy",
        "service": "medivault-backend",
        "version": "0.1.0",
        "environment": "development",
    }
    assert Health.model_validate(result.json()).version == "0.1.0"
    with pytest.raises(ValidationError):
        Health.model_validate({**result.json(), "status": "ready"})


def test_readiness(client):
    result = client.get("/api/v1/ready")
    assert result.status_code == 503
    assert result.json() == {
        "status": "unavailable",
        "dependencies": {"database": "unavailable"},
    }


def test_docs(client):
    assert "Swagger UI" in client.get("/docs").text
    paths = client.get("/openapi.json").json()["paths"]
    assert set(paths) == {
        "/api/v1/emergency" + suffix
        for suffix in (
            "/requests",
            "/requests/{rid}/read",
            "/requests/{rid}/reviews",
            "/history/{hospital}",
        )
    } | {
        "/api/v1/caregivers" + suffix
        for suffix in (
            "",
            "/invitations",
            "/{gid}/accept",
            "/{gid}/decline",
            "/{gid}/revoke",
            "/{gid}/settings",
            "/{gid}/versions/{vid}",
        )
    } | {
        "/api/v1/consents" + suffix
        for suffix in (
            "",
            "/{cid}/decision",
            "/{cid}/revoke",
            "/doctor/{hospital}",
            "/doctor/{hospital}/{cid}/versions/{vid}",
            "/doctor/{hospital}/{cid}/upload",
        )
    } | {"/api/v1/patients/me/access-history"} | {
        "/api/v1/hospitals" + suffix
        for suffix in (
            "",
            "/{hospital}/passkey",
            "/{hospital}/verify",
            "/{hospital}/invitations",
            "/{hospital}/accept",
            "/{hospital}/team",
            "/{hospital}/deactivate/{member}",
            "/{hospital}/lookup",
            "/matches/{match_id}/decision",
            "/{hospital}/matches",
            "/{hospital}/drafts",
        )
    } | {
        "/api/v1/" + suffix
        for suffix in (
            "admin/events",
            "admin/export",
            "admin/cases/{ticket}",
            "patients/me/requests",
            "patients/me/requests/{ticket}/withdraw",
            "subscriptions/me",
            "subscriptions/organizations/{hospital}",
            "insurance/policies",
            "insurance/policies/{policy}",
            "insurance/policies/{policy}/claims",
            "insurance/claims/{claim}",
            "donation-preference",
            "notifications",
        )
    } | {
        "/api/v1/records" + suffix
        for suffix in (
            "",
            "/{record_id}",
            "/activity",
            "/{record_id}/versions/{version_id}/content",
            "/{record_id}/versions/{version_id}/retry",
            "/search",
            "/{rid}/versions/{vid}/ask",
            "/{rid}/versions/{vid}/answers/{receipt}/feedback",
            "/{rid}/versions/{vid}/extract",
            "/{rid}/versions/{vid}/corrections",
        )
    } | {
        "/api/v1/patients/me" + suffix
        for suffix in ("", "/timeline", "/contacts", "/contacts/{contact_id}")
    } | {"/", "/api/v1/health", "/api/v1/ready"} | {
        "/api/v1/auth/" + path
        for path in (
            "register",
            "otp/verify",
            "login",
            "session",
            "refresh",
            "logout",
            "password-reset",
            "password-reset/confirm",
        )
    }


def test_unknown(client):
    response = client.get("/unknown")
    assert response.status_code == 404
    assert response.json()["error"] == {
        "code": "not_found",
        "message": "Not Found",
        "request_id": response.headers["x-request-id"],
    }


def test_correlation(client):
    ids = {
        client.get("/", headers={"x-request-id": "untrusted"}).headers["x-request-id"]
        for _ in range(2)
    }
    assert len(ids) == 2
    assert all(UUID(value).version == 4 for value in ids)


@pytest.mark.parametrize("allowed", [True, False])
def test_cors(client, allowed):
    origin = "http://localhost:3000" if allowed else "http://localhost:3001"
    headers = {"Origin": origin}
    result = client.get("/api/v1/health", headers=headers)
    assert result.headers.get("access-control-allow-origin") == (origin if allowed else None)
    if allowed:
        assert result.headers["access-control-allow-credentials"] == "true"
    preflight = client.options(
        "/api/v1/health", headers={**headers, "Access-Control-Request-Method": "GET"}
    )
    assert preflight.status_code == (200 if allowed else 400)


def test_errors(client, capsys):
    @client.app.get("/failure")
    def failure(value: int):
        raise ValueError("private-marker")

    for value, status in [("private-marker", 422), ("1", 500)]:
        result = client.get("/failure", params={"value": value})
        assert result.status_code == status
        assert result.json()["error"]["request_id"] == result.headers["x-request-id"]
        assert "private-marker" not in result.text
        assert "Traceback" not in result.text
    assert "private-marker" not in capsys.readouterr().err
