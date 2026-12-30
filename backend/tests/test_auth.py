from pathlib import Path
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.core.config import Settings
from app.main import create_app
from app.modules import auth
from app.modules.mock_otp import code_for

BASE = "/api/v1/auth/"
ORIGIN = "http://localhost:3000"
PASSWORD = "synthetic sample for local testing"
NEW = "synthetic replacement for local testing"


@pytest.fixture
def api():
    path = Path(__file__).resolve().parents[1] / ".env.test"
    if not path.exists():
        pytest.skip("Requires isolated PostgreSQL test setup")
    settings = Settings(_env_file=path, app_env="test")
    with TestClient(create_app(settings), base_url="https://localhost") as client:
        engine = client.app.state.engine
        client.headers.update({"Origin": ORIGIN, "X-MediVault-CSRF": "1"})
        with engine.connect() as conn:
            tx = conn.begin()
            try:
                assert conn.execute(text("select current_database(),current_user")).one() == (
                    "medivault_test",
                    "medivault_test_app",
                )
                client.app.state.engine = conn
                client.login = f"{uuid4()}@example.invalid"
                yield client
            finally:
                client.app.state.engine = engine
                tx.rollback()


def start(api, reset=False):
    data = {"login": api.login}
    if not reset:
        data["password"] = PASSWORD
    result = api.post(BASE + ("password-reset" if reset else "register"), json=data)
    assert result.status_code == 202
    assert set(result.json()) == {"challenge_id", "delivery"}
    key = result.json()["challenge_id"]
    return {"challenge_id": key, "code": code_for(UUID(key), "test")}


def login(api, password=PASSWORD):
    return api.post(BASE + "login", json={"login": api.login, "password": password})


def register(api):
    proof = start(api)
    assert api.post(BASE + "otp/verify", json=proof).status_code == 200
    assert api.post(BASE + "otp/verify", json=proof).status_code == 401


def test_session_rotation_and_replay(api):
    register(api)
    assert login(api, NEW).status_code == 401
    result = login(api)
    assert result.status_code == 200
    assert result.headers["cache-control"] == "no-store"
    assert len(result.headers.get_list("set-cookie")) == 2
    for header in result.headers.get_list("set-cookie"):
        assert all(x in header for x in ("HttpOnly", "Secure", "SameSite=strict", "Path=/"))
    old = dict(api.cookies)
    assert api.get(BASE + "session").status_code == 200
    assert api.post(BASE + "refresh").status_code == 200
    current = dict(api.cookies)
    assert current != old
    api.cookies.clear()
    api.cookies.update(old)
    assert api.get(BASE + "session").status_code == 401
    assert api.post(BASE + "refresh").status_code == 401
    api.cookies.clear()
    api.cookies.update(current)
    assert api.get(BASE + "session").status_code == 401
    assert api.post(BASE + "refresh").status_code == 401


def test_logout(api):
    register(api)
    assert login(api).status_code == 200
    old = dict(api.cookies)
    assert api.post(BASE + "logout").status_code == 204
    assert not api.cookies
    api.cookies.update(old)
    assert api.get(BASE + "session").status_code == 401
    assert api.post(BASE + "refresh").status_code == 401


def test_reset_revokes_sessions_and_other_challenges(api):
    unknown = start(api, True)
    register(api)
    assert login(api).status_code == 200
    one, two = start(api, True), start(api, True)
    for proof, status in ((unknown, 401), (one, 204), (one, 401), (two, 401)):
        r = api.post(BASE + "password-reset/confirm", json={**proof, "new_password": NEW})
        assert r.status_code == status
    assert api.get(BASE + "session").status_code == 401
    assert api.post(BASE + "refresh").status_code == 401
    assert login(api).status_code == 401
    assert login(api, NEW).status_code == 200
    assert api.post(BASE + "otp/verify", json=start(api)).status_code == 401


def test_attempts_and_limits(api):
    proof = start(api)
    wrong = {**proof, "code": str((int(proof["code"]) + 1) % 1000000).zfill(6)}
    for _ in range(5):
        assert api.post(BASE + "otp/verify", json=wrong).status_code == 401
    assert api.post(BASE + "otp/verify", json=proof).status_code == 401
    for _ in range(5):
        assert login(api).status_code == 401
    assert login(api).status_code == 429


def test_expiry(api, monkeypatch):
    now = auth.time.time()
    register(api)
    assert login(api).status_code == 200
    proof = start(api, True)
    monkeypatch.setattr(auth, "time", type("Clock", (), {"time": lambda: now + 700}))
    assert (
        api.post(
            BASE + "password-reset/confirm", json={**proof, "new_password": NEW}
        ).status_code
        == 401
    )
    assert api.get(BASE + "session").status_code == 401
    assert api.post(BASE + "refresh").status_code == 200
    monkeypatch.setattr(auth, "time", type("Clock", (), {"time": lambda: now + 700000}))
    assert api.post(BASE + "refresh").status_code == 401


def test_origin_and_validation(api):
    assert (
        api.post(BASE + "refresh", headers={"Origin": "https://example.invalid"}).status_code
        == 403
    )
    del api.headers["X-MediVault-CSRF"]
    assert api.post(BASE + "refresh").status_code == 403
    api.headers["X-MediVault-CSRF"] = "1"
    for change in ({"role": "admin"}, {"password": "short"}, {"login": "real@example.com"}):
        result = api.post(
            BASE + "register", json={"login": api.login, "password": PASSWORD, **change}
        )
        assert result.status_code == 422
        assert PASSWORD not in result.text


def test_production_mock_disabled():
    with pytest.raises(RuntimeError):
        code_for(uuid4(), "production")
    with TestClient(
        create_app(Settings(_env_file=None, app_env="production", debug=False))
    ) as c:
        assert (
            c.post(BASE + "password-reset", json={"login": "demo@example.invalid"}).status_code
            == 503
        )


def test_storage_permissions_and_hashes(api):
    register(api)
    assert login(api).status_code == 200
    conn = api.app.state.engine
    row = conn.execute(
        text("""
        SELECT c.password_hash,t.access_digest,t.refresh_digest
        FROM medivault.users u JOIN medivault.credentials c ON c.user_id=u.id
        JOIN medivault.user_sessions s ON s.user_id=u.id
        JOIN medivault.session_tokens t ON t.family=s.id WHERE u.login=:login
    """),
        {"login": api.login},
    ).one()
    assert row.password_hash.startswith("$argon2id$")
    assert row.access_digest == auth.digest(api.cookies["__Host-mv-access"])
    assert row.refresh_digest == auth.digest(api.cookies["__Host-mv-refresh"])
    assert conn.scalar(
        text("""
        SELECT NOT has_table_privilege('medivault.auth_events','SELECT,UPDATE,DELETE,TRUNCATE')
        AND has_column_privilege('medivault.auth_events','request_id','INSERT')
    """)
    )


def test_audit_failure_withholds_session(api, monkeypatch):
    from sqlalchemy.exc import OperationalError

    register(api)
    query = auth.Auth.query

    def unavailable(self, statement, **values):
        if "auth_events" in statement:
            raise OperationalError("private", {}, Exception("private"))
        return query(self, statement, **values)

    monkeypatch.setattr(auth.Auth, "query", unavailable)
    response = login(api)
    assert response.status_code == 503
    assert "private" not in response.text
    assert "set-cookie" not in response.headers
    conn = api.app.state.engine
    assert conn.in_transaction()
    assert (
        conn.scalar(
            text("""
        SELECT count(*) FROM medivault.user_sessions s
        JOIN medivault.users u ON u.id=s.user_id WHERE u.login=:login
    """),
            {"login": api.login},
        )
        == 0
    )


def test_reset_throttle_and_purpose(api):
    proof = start(api)
    assert (
        api.post(
            BASE + "password-reset/confirm", json={**proof, "new_password": NEW}
        ).status_code
        == 401
    )
    for _ in range(3):
        start(api, True)
    assert api.post(BASE + "password-reset", json={"login": api.login}).status_code == 429
    assert api.post(BASE + "otp/verify", json=proof).status_code == 200


def test_credentialed_preflight(api):
    for origin, status in ((ORIGIN, 200), ("https://example.invalid", 400)):
        response = api.options(
            BASE + "login",
            headers={
                "Origin": origin,
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "X-MediVault-CSRF, Content-Type",
            },
        )
        assert response.status_code == status
        if status == 200:
            assert response.headers["access-control-allow-origin"] == ORIGIN
            assert response.headers["access-control-allow-credentials"] == "true"
        else:
            assert "access-control-allow-origin" not in response.headers
