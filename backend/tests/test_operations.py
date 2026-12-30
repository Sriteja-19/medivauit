"""Synthetic platform controls. All database writes roll back."""

import hashlib
import logging
import time
from uuid import UUID, uuid4

import pytest
from sqlalchemy.exc import OperationalError

from app.modules import storage
from app.modules.auth import Auth
from tests.test_auth import api as api
from tests.test_auth import login
from tests.test_hospitals import ROOT, register_org, switch, verify
from tests.test_patients import ME, create, match
from tests.test_vault import ROOT as VAULT
from tests.test_vault import sample, upload

CASES = ME + "/requests"
ADMIN = "/api/v1/admin/"
DASH = ADMIN + "events"


def open_case(api, profile, kind):
    result = api.post(CASES, json={"kind": kind}, headers=match(profile))
    assert result.status_code == 201, result.text
    return result.json()["id"]


def configure(api, monkeypatch):
    create(api)
    path = register_org(api)
    cookies = verify(api, path, monkeypatch)
    assert api.get(DASH).status_code == 403
    item = api.get(ROOT).json()["memberships"][0]
    settings = api.app.state.settings
    api.app.state.settings = settings.model_copy(
        update={"operator_member": UUID(item["id"]), "operator_factor": uuid4()}
    )
    assert api.get(DASH).status_code == 403
    api.app.state.settings = api.app.state.settings.model_copy(
        update={"operator_factor": UUID(item["factor"])}
    )
    assert api.get(DASH).status_code == 200
    return cookies


def advance(api, ticket, revision, status):
    return api.post(ADMIN + "cases/" + ticket, json={"revision": revision, "status": status})


def test_patient_requests(api, caplog):
    assert api.get(DASH).status_code == api.get(CASES).status_code == 401
    p = create(api)
    assert api.get(DASH).status_code == 403
    assert api.post(ADMIN + "export").status_code == 403
    logger = logging.getLogger("medivault.http")
    logger.addHandler(caplog.handler)
    marker = "FICTIONAL-SENSITIVE-TEXT-174"
    assert (
        api.post(CASES, headers=match(p), json={"kind": "support", "text": marker}).status_code
        == 422
    )
    logger.removeHandler(caplog.handler)
    assert "http.request" in caplog.text and marker not in caplog.text
    key = open_case(api, p, "support")
    assert api.post(CASES, headers=match(p), json={"kind": "support"}).status_code == 409
    cookies = dict(api.cookies)
    api.cookies.clear()
    other = create(api)
    assert not api.get(CASES).json()["items"]
    path = CASES + "/" + key + "/withdraw"
    assert api.post(path, headers=match(other)).status_code == 404
    switch(api, cookies)
    assert api.post(path, headers=match(p)).status_code == 200
    assert api.post(path, headers=match(p)).status_code == 409
    assert api.get(CASES).json()["items"][0]["status"] == "withdrawn"


def test_queue_privilege_and_redaction(api, monkeypatch):
    p = create(api)
    email = api.login
    owner = dict(api.cookies)
    ticket = open_case(api, p, "export")
    waiting = register_org(api)
    from types import SimpleNamespace

    challenge = api.post(waiting + "/passkey").json()
    with monkeypatch.context() as patch:
        patch.setattr(
            "webauthn.verify_registration_response",
            lambda **kw: SimpleNamespace(
                credential_id=uuid4().bytes, credential_public_key=b"synthetic", sign_count=1
            ),
        )
        assert (
            api.post(
                waiting + "/verify", json={"id": challenge["id"], "credential": {}}
            ).status_code
            == 200
        )
    pending = api.get(ROOT).json()["memberships"][0]
    api.cookies.clear()
    configure(api, monkeypatch)
    self_ticket = open_case(api, api.get(ME).json(), "erasure")
    assert advance(api, self_ticket, 0, "reviewing").status_code == 404
    result = api.get(DASH)
    assert result.headers["cache-control"] == "no-store"
    assert email not in result.text and p["patient_id"] not in result.text
    assert pending["id"] in result.text and pending["factor"] not in result.text
    assert ticket in result.text and self_ticket not in result.text
    assert advance(api, ticket, 0, "contained").status_code == 409
    assert advance(api, ticket, 0, "reviewing").status_code == 200
    assert advance(api, ticket, 0, "reviewing").status_code == 409
    assert advance(api, ticket, 1, "closed").status_code == 409
    assert advance(api, ticket, 1, "referred").status_code == 200
    export = api.post(ADMIN + "export").json()
    assert set(export) == {"hours", "outcomes"} and export["hours"] == 24
    assert set(export["outcomes"]) == {"successful", "denied", "failed"}
    assert all(type(v) is int for v in export["outcomes"].values())
    now = time.time()
    monkeypatch.setattr(time, "time", lambda: now + 301)
    assert api.get(DASH).status_code == api.post(ADMIN + "export").status_code == 403
    switch(api, owner)
    assert api.get(CASES).json()["items"][0]["status"] == "referred"


def test_incident_and_audit_outage(api, monkeypatch):
    p = create(api)
    email = api.login
    ticket = open_case(api, p, "security")
    owner = dict(api.cookies)
    api.cookies.clear()
    operator = configure(api, monkeypatch)
    assert advance(api, ticket, 0, "reviewing").status_code == 200
    original = Auth.query

    def fail(self, statement, **params):
        if "INSERT INTO medivault.operator_actions" in statement:
            raise OperationalError("offline", {}, Exception())
        return original(self, statement, **params)

    with monkeypatch.context() as patch:
        patch.setattr(Auth, "query", fail)
        assert advance(api, ticket, 1, "contained").status_code == 503
        assert api.get(DASH).status_code == api.post(ADMIN + "export").status_code == 503
    switch(api, owner)
    assert api.get(ME).status_code == 200
    switch(api, operator)
    assert advance(api, ticket, 1, "contained").status_code == 200
    switch(api, owner)
    assert api.get(ME).status_code == 401
    api.cookies.clear()
    api.login = email
    assert login(api).status_code == 200
    assert api.get(CASES).json()["items"][0]["status"] == "contained"
    switch(api, operator)
    assert advance(api, ticket, 2, "closed").status_code == 200


def test_restricted_restore(api, tmp_path, monkeypatch):
    # Same Windows identity only. Re-ingest a verified test copy via the normal upload path.
    p = create(api)
    raw = sample()
    checksum = hashlib.sha256(raw).digest()
    backup = tmp_path / "synthetic.dpapi"
    backup.write_bytes(storage.envelope(raw))
    sealed = backup.read_bytes()
    assert raw not in sealed
    with pytest.raises(OSError):
        storage.verified(sealed[:-12], checksum)
    with pytest.raises(OSError):
        storage.verified(sealed, bytes(32))
    recovered = storage.verified(sealed, checksum)
    monkeypatch.setattr(storage, "scan", lambda *_: "ready")
    item = upload(api, p, recovered).json()
    path = VAULT + "/" + item["id"] + "/versions/" + item["job_id"] + "/content"
    assert api.get(path).content == raw
    api.cookies.clear()
    create(api)
    assert api.get(path).status_code == 404
