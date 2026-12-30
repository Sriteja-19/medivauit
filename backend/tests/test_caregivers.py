"""Synthetic family access, including real concurrent PostgreSQL reservations."""

import time
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import OperationalError

from app.modules import caregivers, storage
from app.modules.auth import Auth, Denied
from tests.test_auth import BASE, NEW, PASSWORD, login, start
from tests.test_auth import api as api
from tests.test_hospitals import switch
from tests.test_patients import create, match
from tests.test_vault import sample, upload

ROOT = "/api/v1/caregivers"


def who(api):
    api.cookies.clear()
    profile = create(api)
    return api.login, dict(api.cookies), profile


@pytest.fixture
def people(api, monkeypatch):
    monkeypatch.setattr(storage, "scan", lambda *_: "ready")
    guest = who(api)
    owner = who(api)
    record = upload(api, owner[2], sample()).json()
    second = upload(api, owner[2], sample(color="blue"), record["id"]).json()
    return owner, guest, record, second


def invite(api, email, ids, key=None, minutes=30, alerts=True):
    return api.post(
        ROOT + "/invitations",
        headers={"Idempotency-Key": str(key or uuid4())},
        json={"login": email, "version_ids": ids, "minutes": minutes, "alerts": alerts},
    )


def dashboard(api):
    response = api.get(ROOT)
    assert response.status_code == 200, response.text
    assert response.headers["cache-control"] == "no-store"
    return response.json()


def accept(api, path, password=PASSWORD):
    return api.post(path + "/accept", json={"password": password})


def test_family_scope(api, people):
    owner, guest, first, other = people
    vid = first["job_id"]
    key = uuid4()
    assert invite(api, owner[0], [vid]).status_code == 422
    assert invite(api, guest[0], [vid, vid]).status_code == 422
    assert invite(api, guest[0], [str(uuid4())]).status_code == 404
    for _ in range(2):
        assert invite(api, guest[0], [vid], key).status_code == 202
    assert invite(api, guest[0], [other["job_id"]], key).status_code == 409
    assert invite(api, guest[0], [vid]).status_code == 409
    row = dashboard(api)["items"][0]
    path = ROOT + "/" + row["id"]
    get = path + "/versions/" + vid
    assert accept(api, path).status_code == 404
    stranger = who(api)
    assert dashboard(api)["items"] == []
    assert accept(api, path).status_code == 404
    assert api.get(get).status_code == 404
    assert api.post(path + "/revoke").status_code == 404
    switch(api, guest[1])
    assert dashboard(api)["items"][0]["versions"] == []
    assert api.get(get).status_code == 403
    assert accept(api, path, NEW).status_code == 403
    assert accept(api, path).status_code == 200
    assert accept(api, path).status_code == 409
    item = dashboard(api)["items"][0]
    assert [v["id"] for v in item["versions"]] == [vid]
    assert "alert" in item
    assert api.patch(path + "/settings", json={"muted": True}).status_code == 200
    assert "alert" not in dashboard(api)["items"][0]
    assert api.get(get).content == sample()
    assert api.get(get.replace(vid, other["job_id"])).status_code == 404
    assert api.get("/api/v1/records/" + first["id"]).status_code == 404
    assert invite(api, stranger[0], [vid]).status_code == 404
    assert api.post(path + "/revoke").status_code == 404
    switch(api, owner[1])
    assert api.post(path + "/revoke").status_code == 204
    assert api.post(path + "/revoke").status_code == 204
    switch(api, guest[1])
    assert api.get(get).status_code == 403
    item = dashboard(api)["items"][0]
    assert item["versions"] == [] and "alert" not in item
    switch(api, owner[1])
    assert {"accepted", "downloaded", "revoked", "download denied"} <= {
        e["event"] for e in dashboard(api)["activity"]
    }
    api.cookies.clear()
    assert api.get(ROOT).status_code == 401
    assert api.get(get).status_code == 401


def test_limit_decline_expiry(api, people, monkeypatch):
    owner, guest, first, other = people
    two = who(api)
    three = who(api)
    switch(api, owner[1])
    ids = [first["job_id"], other["job_id"]]
    assert invite(api, guest[0], ids, minutes=1, alerts=False).status_code == 202
    first_path = ROOT + "/" + dashboard(api)["items"][0]["id"]
    assert invite(api, two[0], ids, minutes=1).status_code == 202
    assert invite(api, three[0], ids).status_code == 409
    switch(api, guest[1])
    assert accept(api, first_path).status_code == 200
    item = dashboard(api)["items"][0]
    assert len(item["versions"]) == 2 and "alert" not in item
    assert api.patch(first_path + "/settings", json={"muted": False}).status_code == 403
    switch(api, owner[1])
    assert invite(api, three[0], ids).status_code == 409
    switch(api, two[1])
    second_path = ROOT + "/" + dashboard(api)["items"][0]["id"]
    assert api.post(second_path + "/decline").status_code == 200
    assert accept(api, second_path).status_code == 409
    switch(api, owner[1])
    assert invite(api, three[0], ids, minutes=1).status_code == 202
    moment = time.time()
    monkeypatch.setattr(time, "time", lambda: moment + 61)
    switch(api, guest[1])
    assert api.get(first_path + "/versions/" + ids[0]).status_code == 403
    assert dashboard(api)["items"][0]["status"] == "expired"
    switch(api, three[1])
    assert accept(api, ROOT + "/" + dashboard(api)["items"][0]["id"]).status_code == 409
    switch(api, owner[1])
    assert invite(api, two[0], ids).status_code == 202


def test_account_recovery(api, people):
    _, guest, first, _ = people
    assert invite(api, guest[0], [first["job_id"]]).status_code == 202
    path = ROOT + "/" + dashboard(api)["items"][0]["id"]
    switch(api, guest[1])
    assert accept(api, path).status_code == 200
    api.login = guest[0]
    proof = start(api, True)
    assert (
        api.post(
            BASE + "password-reset/confirm", json={**proof, "new_password": NEW}
        ).status_code
        == 204
    )
    assert login(api, NEW).status_code == 200
    assert api.get(path + "/versions/" + first["job_id"]).status_code == 403


def test_deleted_and_audit_failure(api, people, monkeypatch):
    owner, guest, first, _ = people
    vid = first["job_id"]
    assert invite(api, guest[0], [vid]).status_code == 202
    path = ROOT + "/" + dashboard(api)["items"][0]["id"]
    switch(api, guest[1])
    assert accept(api, path).status_code == 200
    original = Auth.query

    def outage(self, sql, **params):
        if "INSERT INTO medivault.caregiver_events" in sql:
            raise OperationalError("private", {}, Exception("private"))
        return original(self, sql, **params)

    with monkeypatch.context() as patch:
        patch.setattr(Auth, "query", outage)
        assert api.get(path + "/versions/" + vid).status_code == 503
    switch(api, owner[1])
    assert (
        api.delete("/api/v1/records/" + first["id"], headers=match(owner[2])).status_code == 202
    )
    switch(api, guest[1])
    assert api.get(path + "/versions/" + vid).status_code == 404
    item = dashboard(api)["items"][0]
    assert item["versions"] == [] and "alert" not in item


def test_three_concurrent_reservations(api):
    # Three separate connections hold reservations and rows until all have tried.
    conn = api.app.state.engine
    pid = conn.scalar(
        text("""SELECT p.id FROM medivault.patients p
        JOIN medivault.users u ON u.id=p.user_id WHERE u.login='sample-one@example.invalid'""")
    )
    assert pid
    start_gate = Barrier(3, timeout=10)
    finish_gate = Barrier(3, timeout=10)

    def reserve(_):
        with conn.engine.connect() as db:
            tx = db.begin()
            try:
                auth = Auth(db, "test")
                actor = uuid4()
                auth.query(
                    "INSERT INTO medivault.users(id,login) VALUES (:id,:login)",
                    id=actor,
                    login=f"{actor}@example.invalid",
                )
                start_gate.wait()
                try:
                    result = caregivers.reserve_slot(auth, pid)
                    auth.query(
                        """INSERT INTO medivault.caregivers
                        (id,patient,recipient,generation,slot,created,expires,alerts,
                        request_key,fingerprint)
                        VALUES (:id,:pid,:actor,1,:slot,:start,:end,false,:key,:digest)""",
                        id=uuid4(),
                        pid=pid,
                        actor=actor,
                        slot=result,
                        start=auth.now,
                        end=auth.now + 600,
                        key=uuid4(),
                        digest=bytes(32),
                    )
                except Denied as exc:
                    result = exc.status
                finish_gate.wait()
                return result
            finally:
                tx.rollback()

    with ThreadPoolExecutor(max_workers=3) as pool:
        assert sorted(pool.map(reserve, range(3))) == [1, 2, 409]
