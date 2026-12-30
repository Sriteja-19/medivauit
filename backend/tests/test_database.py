from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError, OperationalError, ProgrammingError
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.database import build_engine
from app.main import create_app
from app.models import Patient, User
from app.repositories import add_patient, find_patient, seed


@pytest.fixture(scope="module")
def config():
    path = Path(__file__).resolve().parents[1] / ".env.test"
    if not path.exists():
        pytest.skip("Requires isolated PostgreSQL test setup")
    return Settings(_env_file=path, app_env="test")


@pytest.fixture
def session(config):
    engine = build_engine(config)
    with engine.connect() as conn:
        with conn.begin() as tx:
            assert conn.execute(text("select current_database(), current_user")).one() == (
                "medivault_test",
                "medivault_test_app",
            )
            with Session(conn, join_transaction_mode="create_savepoint") as s:
                yield s
            tx.rollback()
    engine.dispose()


def test_seed_and_relationship(session):
    seed(session)
    seed(session)
    for login in ("sample-one@example.invalid", "sample-two@example.invalid"):
        assert session.scalars(select(User).filter_by(login=login)).one().patient is not None
    patient = add_patient(session, f"  {uuid4()}@EXAMPLE.INVALID ")
    key = patient.id
    assert key.version == 4
    session.expire_all()
    assert find_patient(session, key).user.login.endswith("@example.invalid")
    assert find_patient(session, uuid4()) is None


@pytest.mark.parametrize(
    "case", ["duplicate", "unnormalized", "missing_user", "second_patient"]
)
def test_constraints(session, case):
    patient = add_patient(session, f"{uuid4()}@example.invalid")
    row = {
        "duplicate": User(login=patient.user.login),
        "unnormalized": User(login=" BAD "),
        "missing_user": Patient(user_id=uuid4()),
        "second_patient": Patient(user_id=patient.user_id),
    }[case]
    with pytest.raises(IntegrityError) as failure:
        session.add(row)
        session.flush()
    assert (
        failure.value.orig.sqlstate
        == {
            "duplicate": "23505",
            "unnormalized": "23514",
            "missing_user": "23503",
            "second_patient": "23505",
        }[case]
    )


@pytest.mark.parametrize(
    "sql",
    [
        "CREATE TABLE medivault.forbidden(id int)",
        "DELETE FROM medivault.users WHERE false",
        "UPDATE medivault.patients SET id=id WHERE false",
        "SELECT * FROM medivault.auth_events",
        "SELECT * FROM medivault.operator_actions",
        "UPDATE medivault.case_steps SET revision=revision WHERE false",
        "DELETE FROM medivault.service_cases WHERE false",
        "SELECT * FROM medivault.alembic_version",
    ],
)
def test_denied(session, sql):
    with pytest.raises(ProgrammingError) as failure:
        session.execute(text(sql))
    assert failure.value.orig.sqlstate == "42501"


def test_live_readiness_and_recovery(config, monkeypatch):
    with TestClient(create_app(config)) as client:
        path = "/api/v1/ready"
        assert client.get(path).json() == {
            "status": "ready",
            "dependencies": {"database": "ready"},
        }
        with monkeypatch.context() as patch:

            def outage():
                raise OperationalError("secret", {}, Exception("private"))

            patch.setattr(client.app.state.engine, "connect", outage)
            response = client.get(path)
            assert response.status_code == 503
            assert response.json() == {
                "status": "unavailable",
                "dependencies": {"database": "unavailable"},
            }
            assert client.get("/api/v1/health").status_code == 200
        assert client.get(path).status_code == 200


def test_connection_refused_then_recovered(config):
    import socket

    from sqlalchemy import create_engine

    with TestClient(create_app(config)) as client, socket.socket() as unused:
        unused.bind(("127.0.0.1", 0))
        # Bound, non-listening port models a stopped server without stopping PostgreSQL.
        url = client.app.state.engine.url.set(port=unused.getsockname()[1], password="dummy")
        offline = create_engine(url, connect_args={"connect_timeout": 2})
        original = client.app.state.engine
        try:
            client.app.state.engine = offline
            assert client.get("/api/v1/ready").status_code == 503
            assert client.get("/api/v1/health").status_code == 200
        finally:
            client.app.state.engine = original
            offline.dispose()
        assert client.get("/api/v1/ready").status_code == 200
