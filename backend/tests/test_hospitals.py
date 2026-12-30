"""Database authorization tests. Only the two WebAuthn verifier calls are simulated."""

from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest
import webauthn
from sqlalchemy import text

from app.database import transaction
from app.modules.auth import Auth
from app.modules.staff import review
from tests.test_auth import api as api
from tests.test_patients import create

ROOT = "/api/v1/hospitals"


def switch(api, cookies):
    api.cookies.clear()
    api.cookies.update(cookies)


def register_org(api):
    response = api.post(ROOT, json={"name": "Synthetic Centre", "kind": "Clinic"})
    assert response.status_code == 201, response.text
    return ROOT + "/" + response.json()["id"]


def verify(api, path, monkeypatch):
    key = uuid4().bytes
    proof = SimpleNamespace(
        credential_id=key, credential_public_key=b"test", sign_count=1, new_sign_count=2
    )
    for action in ("enroll", "unlock"):
        result = api.post(path + "/passkey")
        assert result.status_code == 200, result.text
        body = result.json()
        assert body["action"] == action
        data = {"id": body["id"], "credential": {}}
        with monkeypatch.context() as patch:
            fn = "registration" if action == "enroll" else "authentication"
            patch.setattr(webauthn, "verify_" + fn + "_response", lambda **kw: proof)
            result = api.post(path + "/verify", json=data)
            assert result.status_code == 200, result.text
            assert api.post(path + "/verify", json=data).status_code == 403
        if action == "enroll":
            assert api.post(path + "/passkey").status_code == 403
            item = api.get(ROOT).json()["memberships"][0]
            with transaction(api.app.state.engine) as db:
                review(Auth(db, "test"), UUID(item["id"]), UUID(item["factor"]), True)
    return dict(api.cookies)


def test_gate(api):
    assert api.get(ROOT).status_code == 401
    create(api)
    path = register_org(api)
    assert api.get(path + "/team").status_code == 403
    assert (
        api.post(path + "/invitations", json={"role": "Doctor", "login": api.login}).status_code
        == 403
    )
    challenge = api.post(path + "/passkey").json()
    data = {"id": challenge["id"], "credential": {}}
    assert api.post(path + "/verify", json=data).status_code == 403
    assert api.post(path + "/verify", json=data).status_code == 403
    assert api.get(ROOT).json()["memberships"][0]["factor"] is None
    assert api.get(ROOT).headers["cache-control"] == "no-store"


@pytest.mark.parametrize("role", ["Doctor", "Nurse", "Receptionist"])
def test_staff(api, monkeypatch, role):
    patient = create(api)
    path = register_org(api)
    admin = verify(api, path, monkeypatch)
    data = {"patient_id": patient["patient_id"]}
    assert api.post(path + "/lookup", json=data).status_code == 403
    foreign = register_org(api)
    assert api.get(foreign + "/team").status_code == 403
    api.cookies.clear()
    create(api)
    invitee = dict(api.cookies)
    assert api.get(path + "/team").status_code == 403
    switch(api, admin)
    assert (
        api.post(path + "/invitations", json={"role": role, "login": api.login}).status_code
        == 202
    )
    assert api.post(path + "/accept").status_code == 404
    mid = api.get(path + "/team").json()["items"][0]["id"]
    switch(api, invitee)
    assert api.post(path + "/passkey").status_code == 403
    assert api.post(path + "/accept").status_code == 200
    assert api.post(path + "/accept").status_code == 404
    active = verify(api, path, monkeypatch)
    assert api.get(path + "/team").status_code == 403
    assert api.post(foreign + "/lookup", json=data).status_code == 403
    result = api.post(path + "/lookup", json=data)
    if role == "Nurse":
        assert result.status_code == 403
    else:
        assert result.status_code == 200, result.text
        item = result.json()
        unknown = api.post(path + "/lookup", json={"patient_id": str(uuid4())}).json()
        assert item.keys() == unknown.keys() == {"id", "state"}
        assert item["state"] == unknown["state"] == "pending"
        route = ROOT + "/matches/" + item["id"] + "/decision"
        draft = {"category": "Lab report", "match_id": item["id"]}
        assert api.post(path + "/drafts", json=draft).status_code in (403, 404)
        assert api.post(route, json={"confirm": True}).status_code == 404
        switch(api, admin)
        assert api.post(route, json={"confirm": True}).status_code == 200
        assert api.post(route, json={"confirm": True}).status_code == 404
        switch(api, active)
        matches = api.get(path + "/matches").json()["items"]
        assert {row["id"]: row["confirmed"] for row in matches} == {
            item["id"]: True,
            unknown["id"]: False,
        }
        assert api.post(path + "/drafts", json=draft).status_code == (
            201 if role == "Doctor" else 403
        )
        assert api.post(path + "/drafts", json={**draft, "file": "invalid"}).status_code == 422
        assert (
            api.app.state.engine.scalar(
                text("select count(*) from medivault.records where patient_id=:pid"),
                {"pid": patient["patient_id"]},
            )
            == 0
        )
    switch(api, admin)
    assert api.post(path + "/deactivate/" + mid).status_code == 200
    switch(api, active)
    assert api.post(path + "/lookup", json=data).status_code == 403
    assert api.post(path + "/passkey").status_code == 403
    assert api.get(ROOT).json()["memberships"] == []


def test_session_binding(api, monkeypatch):
    create(api)
    path = register_org(api)
    verify(api, path, monkeypatch)
    assert api.get(path + "/team").status_code == 200
    api.cookies.delete("__Host-mv-staff")
    assert api.get(path + "/team").status_code == 403
    assert api.get("/api/v1/auth/session").status_code == 200


def test_recovery_requires_new_review(api, monkeypatch):
    from tests.test_auth import BASE, NEW, login, start

    create(api)
    path = register_org(api)
    verify(api, path, monkeypatch)
    proof = start(api, True)
    result = api.post(BASE + "password-reset/confirm", json={**proof, "new_password": NEW})
    assert result.status_code == 204
    assert api.get(path + "/team").status_code == 401
    assert login(api, NEW).status_code == 200
    assert api.get(path + "/team").status_code == 403
    assert api.post(path + "/passkey").json()["action"] == "enroll"


def test_expired_privilege_and_challenge(api, monkeypatch):
    import time

    create(api)
    path = register_org(api)
    verify(api, path, monkeypatch)
    challenge = api.post(path + "/passkey").json()
    now = time.time()
    monkeypatch.setattr(time, "time", lambda: now + 301)
    assert api.get(path + "/team").status_code == 403
    assert (
        api.post(path + "/verify", json={"id": challenge["id"], "credential": {}}).status_code
        == 403
    )
    assert api.get(ROOT).status_code == 200
