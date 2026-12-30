"""End-to-end PostgreSQL policy tests with synthetic verifier and scan verdicts."""

import time
from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import OperationalError

from app.modules import storage
from app.modules.auth import Auth
from tests.test_auth import api as api
from tests.test_hospitals import ROOT, register_org, switch, verify
from tests.test_patients import create
from tests.test_vault import sample, upload

C = "/api/v1/consents"
H = "/api/v1/patients/me/access-history"


def key():
    return {"Idempotency-Key": str(uuid4())}


def review_second(api, org, monkeypatch):
    # The second organization has a separate manual review and step-up.
    from types import SimpleNamespace
    from uuid import UUID

    import webauthn

    from app.database import transaction
    from app.modules.staff import review

    hid = org.split("/")[-1]
    item = next(m for m in api.get(ROOT).json()["memberships"] if m["hospital"] == hid)
    with transaction(api.app.state.engine) as db:
        review(Auth(db, "test"), UUID(item["id"]), UUID(item["factor"]), True)
    challenge = api.post(org + "/passkey").json()["id"]
    token = api.app.state.engine.scalar(
        text("SELECT credential FROM medivault.staff_keys WHERE id=:id"),
        {"id": item["factor"]},
    )
    with monkeypatch.context() as patch:
        proof = SimpleNamespace(credential_id=token, new_sign_count=3)
        patch.setattr(webauthn, "verify_authentication_response", lambda **kw: proof)
        assert (
            api.post(org + "/verify", json={"id": challenge, "credential": {}}).status_code
            == 200
        )


@pytest.fixture
def encounter(api, monkeypatch):
    monkeypatch.setattr(storage, "scan", lambda *_: "ready")
    patient = create(api)
    path = register_org(api)
    admin = verify(api, path, monkeypatch)
    foreign = register_org(api)
    api.cookies.clear()
    create(api)
    account = dict(api.cookies)
    switch(api, admin)
    for org in [path, foreign]:
        if org == foreign:
            review_second(api, foreign, monkeypatch)
        assert (
            api.post(
                org + "/invitations", json={"login": api.login, "role": "Doctor"}
            ).status_code
            == 202
        )
    switch(api, account)
    assert api.post(path + "/accept").status_code == 200
    doctor = verify(api, path, monkeypatch)
    result = api.post(path + "/lookup", json={"patient_id": patient["patient_id"]})
    match = result.json()["id"]
    switch(api, admin)
    assert (
        api.post(ROOT + "/matches/" + match + "/decision", json={"confirm": True}).status_code
        == 200
    )
    switch(api, doctor)
    assert (
        api.post(
            path + "/drafts", json={"match_id": match, "category": "Lab report"}
        ).status_code
        == 201
    )
    return (
        patient,
        admin,
        doctor,
        {
            "hospital": path.split("/")[-1],
            "match_id": match,
            "purpose": "encounter_review",
            "minutes": 30,
        },
        foreign.split("/")[-1],
    )


def ask(api, body, action):
    headers = key()
    payload = {**body, "action": action}
    result = api.post(C, headers=headers, json=payload)
    assert result.status_code == 201, result.text
    assert api.post(C, headers=headers, json=payload).json() == result.json()
    assert api.post(C, headers=headers, json={**payload, "minutes": 10}).status_code == 409
    return result.json()["id"]


def decide(api, cid, **values):
    return api.post(
        C + "/" + cid + "/decision", headers=key(), json={"approve": True, **values}
    )


def send(api, route, headers=None, category="Lab report", color="blue"):
    return api.post(
        route,
        headers=headers or key(),
        files={"file": ("demo.png", sample(color=color), "image/png")},
        data={
            "title": "Synthetic encounter",
            "occurred_on": "2026-01-01",
            "category": category,
        },
    )


def test_grant_and_revoke(api, encounter, monkeypatch):
    patient, admin, doctor, body, foreign = encounter
    read = ask(api, body, "read")
    write = ask(api, body, "upload")
    root = C + "/doctor/" + body["hospital"]
    put = root + "/" + write + "/upload?purpose=encounter_review"
    assert send(api, put).status_code == 403
    assert decide(api, read, version_id=str(uuid4())).status_code == 404
    assert api.get(H).json()["items"] == []
    switch(api, admin)
    item = upload(api, patient, sample()).json()
    vid = item["job_id"]
    other = upload(api, patient, sample(color="red"), item["id"]).json()["job_id"]
    get = root + "/" + read + "/versions/" + vid + "?purpose=encounter_review"
    assert decide(api, read, version_id=vid, minutes=60).status_code == 422
    assert decide(api, read, version_id=str(uuid4())).status_code == 404
    assert decide(api, write, version_id=vid).status_code == 422
    data = {"approve": True, "version_id": vid, "minutes": 10}
    headers = key()
    for _ in range(2):
        assert (
            api.post(C + "/" + read + "/decision", json=data, headers=headers).status_code
            == 200
        )
    assert decide(api, write).status_code == 200
    switch(api, doctor)
    assert api.get(get).content == sample()
    assert api.get(get.replace(vid, other)).status_code == 403
    assert api.get(get.replace("encounter_review", "follow_up")).status_code == 403
    assert api.get(get.replace(body["hospital"], foreign)).status_code == 403
    assert send(api, put.replace(body["hospital"], foreign)).status_code == 403
    switch(api, doctor)
    assert send(api, put.replace(write, read)).status_code == 403
    assert send(api, put, category="Bill").status_code == 403
    headers = key()
    assert send(api, put, headers).status_code == 202
    assert send(api, put, headers).status_code == 202
    assert send(api, put, headers, color="yellow").status_code == 409
    assert send(api, put).status_code == 409
    assert api.app.state.engine.scalar(
        text("""SELECT v.uploader=m.actor
        FROM medivault.consents g JOIN medivault.record_versions v ON v.id=g.contribution
        JOIN medivault.staff_matches x ON x.id=g.match_id JOIN medivault.staff m
        ON m.id=x.member WHERE g.id=:id"""),
        {"id": write},
    )
    original = Auth.query

    def outage(self, sql, **params):
        if "INSERT INTO medivault.consent_events" in sql:
            raise OperationalError("private", {}, Exception("private"))
        return original(self, sql, **params)

    with monkeypatch.context() as patch:
        patch.setattr(Auth, "query", outage)
        assert api.get(get).status_code == 503
    switch(api, admin)
    for cid in [read, write]:
        assert api.post(C + "/" + cid + "/revoke").status_code == 204
    switch(api, doctor)
    assert api.get(get).status_code == 403
    assert send(api, put, headers).status_code == 403
    assert all("version" not in i for i in api.get(root).json()["items"])
    switch(api, admin)
    events = api.get(H).json()["items"]
    assert {
        "requested",
        "approved",
        "downloaded",
        "submitted for scanning",
        "revoked",
        "read denied",
    } <= {e["event"] for e in events}


def test_reject_expire_and_delete(api, encounter, monkeypatch):
    patient, admin, doctor, body, _ = encounter
    read = ask(api, body, "read")
    write = ask(api, body, "upload")
    switch(api, admin)
    item = upload(api, patient, sample()).json()
    assert decide(api, write, approve=False).status_code == 200
    assert decide(api, write).status_code == 409
    assert decide(api, read, version_id=item["job_id"], minutes=1).status_code == 200
    switch(api, doctor)
    root = C + "/doctor/" + body["hospital"]
    path = root + "/" + read + "/versions/" + item["job_id"] + "?purpose=encounter_review"
    assert send(api, root + "/" + write + "/upload?purpose=encounter_review").status_code == 403
    moment = time.time()
    with monkeypatch.context() as patch:
        patch.setattr(time, "time", lambda: moment + 61)
        assert api.get(path).status_code == 403
        assert {i["state"] for i in api.get(root).json()["items"]} == {"expired", "rejected"}
    switch(api, admin)
    from tests.test_patients import match

    assert (
        api.delete("/api/v1/records/" + item["id"], headers=match(patient)).status_code == 202
    )
    switch(api, doctor)
    assert api.get(path).status_code == 404


def test_cross_tenant_verified_doctor(api, encounter, monkeypatch):
    patient, admin, doctor, body, foreign = encounter
    read = ask(api, body, "read")
    write = ask(api, body, "upload")
    switch(api, admin)
    vid = upload(api, patient, sample()).json()["job_id"]
    assert decide(api, read, version_id=vid).status_code == 200
    assert decide(api, write).status_code == 200
    switch(api, doctor)
    root = C + "/doctor/" + body["hospital"]
    get = root + "/" + read + "/versions/" + vid + "?purpose=encounter_review"
    put = root + "/" + write + "/upload?purpose=encounter_review"
    other_org = ROOT + "/" + foreign
    assert api.post(other_org + "/accept").status_code == 200
    review_second(api, other_org, monkeypatch)
    assert api.get(C + "/doctor/" + foreign).json()["items"] == []
    assert api.get(get.replace(body["hospital"], foreign)).status_code == 404
    assert send(api, put.replace(body["hospital"], foreign)).status_code == 404


def test_withdrawal_has_separate_capacity(api, encounter):
    _, admin, _, body, _ = encounter
    cid = ask(api, body, "upload")
    switch(api, admin)
    assert decide(api, cid).status_code == 200
    for _ in range(61):
        if (
            api.post(
                C + "/" + cid + "/decision", headers=key(), json={"approve": False}
            ).status_code
            == 429
        ):
            break
    else:
        pytest.fail("expected ordinary write limit")
    assert api.post(C + "/" + cid + "/revoke").status_code == 204


def test_unused_upload_revocation_and_audit_failure(api, encounter, monkeypatch):
    patient, admin, doctor, body, _ = encounter
    cid = ask(api, body, "upload")
    path = C + "/doctor/" + body["hospital"] + "/" + cid + "/upload?purpose=encounter_review"
    switch(api, admin)
    original = Auth.query

    def fail(self, statement, **values):
        if "INSERT INTO medivault.consent_events" in statement:
            raise OperationalError("private", {}, Exception("private"))
        return original(self, statement, **values)

    with monkeypatch.context() as patch:
        patch.setattr(Auth, "query", fail)
        assert decide(api, cid).status_code == 503
    assert api.get(C).json()["items"][0]["state"] == "pending"
    assert decide(api, cid).status_code == 200
    assert api.post(C + "/" + cid + "/revoke").status_code == 204
    switch(api, doctor)
    assert send(api, path).status_code == 403
    assert api.post(C + "/" + cid + "/revoke").status_code == 404
    switch(api, admin)
    assert api.get("/api/v1/records").json()["items"] == []
    assert api.get(H).json()["items"][0]["event"] == "upload denied"


def test_history_cursor_and_foreign_version(api, encounter):
    patient, admin, doctor, body, _ = encounter
    cid = ask(api, body, "read")
    from tests.test_patients import ME

    other = upload(api, api.get(ME).json(), sample()).json()["job_id"]
    switch(api, admin)
    assert decide(api, cid, version_id=other).status_code == 404
    vid = upload(api, patient, sample()).json()["job_id"]
    assert decide(api, cid, version_id=vid).status_code == 200
    switch(api, doctor)
    route = (
        C
        + "/doctor/"
        + body["hospital"]
        + "/"
        + cid
        + "/versions/"
        + vid
        + "?purpose=follow_up"
    )
    for _ in range(20):
        assert api.get(route).status_code == 403
    switch(api, admin)
    first = api.get(H).json()
    assert len(first["items"]) == 20
    cursor = first["next_cursor"]
    second = api.get(H, params={"before": cursor}).json()
    assert {e["event"] for e in second["items"]} == {"requested", "approved"}
    assert second["next_cursor"] is None
    switch(api, doctor)
    assert api.get(H, params={"before": cursor}).json()["items"] == []
