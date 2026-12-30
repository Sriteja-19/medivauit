"""Development billing, signed event and essential access regressions."""

from uuid import uuid4

import pytest
from sqlalchemy.exc import OperationalError

from app.modules import storage, subscriptions
from app.modules.auth import Auth
from tests.test_auth import api as api
from tests.test_hospitals import register_org, verify
from tests.test_insurance import POLICY, URL
from tests.test_patients import create, match
from tests.test_vault import ROOT, sample, upload

ME = "/api/v1/subscriptions/me"


def post(api, p, action, revision, amount=0, days=0, key=None, path=ME):
    return api.post(
        path,
        headers={**match(p), "Idempotency-Key": str(key or uuid4())},
        json=dict(action=action, revision=revision, amount=amount, days=days),
    )


def test_checkout(api):
    assert api.get(ME).status_code == 401
    p = create(api)
    assert api.get(ME).headers["cache-control"] == "no-store"
    assert api.post(ME, headers=match(p), json={}).status_code == 422
    assert post(api, p, "checkout", 0, 1, 30).status_code == 409
    assert post(api, p, "checkout", 0, 149, 1).status_code == 409
    key = uuid4()
    charge = post(api, p, "checkout", 0, 149, 30, key)
    assert charge.status_code == 200, charge.text
    assert post(api, p, "checkout", 0, 149, 30, key).json() == charge.json()
    assert post(api, p, "cancel", 1, key=key).status_code == 409
    assert post(api, p, "checkout", 0, 149, 30).status_code == 409
    assert post(api, p, "refund", 1, 149).status_code == 409
    view = api.get(ME).json()
    assert view["revision"] == 1 and len(view["invoices"]) == 1
    assert view["invoices"][0]["id"] == charge.json()["event"]
    assert post(api, p, "cancel", 1).status_code == 200
    assert api.get(ME).json()["current"] == "Basic"
    assert post(api, p, "refund", 2, 149).status_code == 200
    assert post(api, p, "refund", 3, 149).status_code == 409
    assert api.get(ME).json()["invoices"][0]["refunded"]
    assert post(api, p, "trial", 3, days=7).status_code == 409
    api.cookies.clear()
    create(api)
    assert not api.get(ME).json()["invoices"]
    assert post(api, p, "checkout", 0, 149, 30, key).status_code == 412


def test_event_replay_and_forgery(api, monkeypatch):
    p = create(api)
    send = subscriptions.deliver
    captured = []

    def observe(auth, event, signature):
        captured.append((event, signature))
        send(auth, event, signature)

    monkeypatch.setattr(subscriptions, "deliver", observe)
    assert post(api, p, "trial", 0, days=7).status_code == 200
    event, signature = captured[0]

    def replay(auth, *args):
        send(auth, event, signature)

    monkeypatch.setattr(subscriptions, "deliver", replay)
    assert post(api, p, "checkout", 1, 149, 30).status_code == 409

    def altered(auth, *args):
        send(auth, event | {"amount": 1}, signature)

    monkeypatch.setattr(subscriptions, "deliver", altered)
    assert post(api, p, "checkout", 1, 149, 30).status_code == 403
    assert api.get(ME).json()["revision"] == 1


@pytest.mark.parametrize(("action", "amount", "days"), [("trial", 0, 7), ("checkout", 149, 30)])
def test_expiry(api, monkeypatch, action, amount, days):
    p = create(api)
    monkeypatch.setattr(storage, "scan", lambda *_: "ready")
    docs = []
    for i in range(11):
        data = sample(color=(i, 10, 20))
        doc = upload(api, p, data).json()
        docs.append(doc["job_id"])
    path = ROOT + "/" + doc["id"] + "/versions/" + doc["job_id"] + "/content"
    policy = api.post(URL, headers=match(p), json=POLICY).json()["id"]
    claims = URL + "/" + policy + "/claims"
    payload = {"reference": "DEMO-A", "documents": docs}
    assert api.post(claims, headers=match(p), json=payload).status_code == 422
    assert post(api, p, action, 0, amount, days).status_code == 200
    ends = api.get(ME).json()["ends"]
    monkeypatch.setattr(subscriptions, "clock", lambda auth: ends - 1)
    assert api.get(ME).json()["current"] == "Plus"
    assert api.post(claims, headers=match(p), json=payload).status_code == 201
    monkeypatch.setattr(subscriptions, "clock", lambda auth: ends)
    assert api.get(ME).json()["status"] == "expired"
    assert post(api, p, "trial", 1, days=7).status_code == 409
    assert (
        api.post(claims, headers=match(p), json=payload | {"reference": "DEMO-B"}).status_code
        == 422
    )
    assert len(api.get(URL).json()["claims"][0]["documents"]) == 11
    assert api.get(path).content == data


def test_billing_audit_failure(api, monkeypatch):
    p = create(api)
    original = Auth.query

    def fail(self, statement, **params):
        if "INSERT INTO medivault.auth_events" in statement:
            raise OperationalError("offline", {}, Exception())
        return original(self, statement, **params)

    with monkeypatch.context() as patch:
        patch.setattr(Auth, "query", fail)
        assert post(api, p, "checkout", 0, 149, 30).status_code == 503
    assert api.get(ME).json()["revision"] == 0


def test_clinic(api, monkeypatch):
    p = create(api)
    org = register_org(api)
    path = "/api/v1/subscriptions/organizations/" + org.split("/")[-1]
    assert api.get(path).status_code == 403
    verify(api, org, monkeypatch)
    assert api.get(path).json()["offer"]["code"] == "Clinic"
    key = uuid4()
    assert post(api, p, "checkout", 0, 5000, 30, key, path).status_code == 200
    assert api.get(ME).json()["status"] == "basic"
    assert post(api, p, "checkout", 0, 149, 30, key).status_code == 409
    api.cookies.clear()
    create(api)
    assert api.get(path).status_code == 403
    assert post(api, p, "checkout", 0, 5000, 30, key, path).status_code == 403
