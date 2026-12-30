"""Synthetic organizer, calendar boundaries, ownership and audit rollback."""

from datetime import date, timedelta

import pytest
from sqlalchemy.exc import OperationalError

from app.api.v1.endpoints import insurance
from app.modules import storage
from app.modules.auth import Auth
from tests.test_auth import api as api
from tests.test_patients import create, match
from tests.test_vault import ROOT, sample, upload

URL = "/api/v1/insurance/policies"
DONATE = "/api/v1/donation-preference"
NOTICES = "/api/v1/notifications"
POLICY = {
    "insurer": "Demo Mutual",
    "reference": "DEMO-15",
    "expires": "2028-02-29",
    "reminders": True,
}


@pytest.mark.parametrize(
    ("days", "enabled", "count"),
    [(-1, True, 0), (0, True, 1), (1, True, 1), (30, True, 1), (31, True, 0), (7, False, 0)],
)
def test_window(days, enabled, count):
    day = date(2028, 2, 29)
    result = insurance.notices(
        [{"id": "test", "expires": day + timedelta(days=days), "reminders": enabled}], day
    )
    assert result["mock"] and len(result["items"]) == count


def test_reminders_and_preference(api, monkeypatch):
    monkeypatch.setattr(insurance, "today", lambda: date(2028, 2, 28))
    assert api.get(URL).status_code == api.get(NOTICES).status_code == 401
    p = create(api)
    h = match(p)
    assert api.post(URL, json=POLICY).status_code == 412
    for bad in (
        {"expires": "2027-02-29"},
        {"reference": "123456"},
        {"patient": "other"},
        {"reminders": "yes"},
    ):
        assert api.post(URL, headers=h, json=POLICY | bad).status_code == 422
    response = api.post(URL, headers=h, json=POLICY)
    assert response.status_code == 201, response.text
    path = URL + "/" + response.json()["id"]
    assert api.post(URL, headers=h, json=POLICY).status_code == 409
    result = api.get(NOTICES)
    assert result.json()["items"][0]["preview"] == "A saved policy expires in 1 day."
    assert "DEMO" not in result.text and "Mutual" not in result.text
    assert result.headers["cache-control"] == "no-store"
    change = {"revision": 1, "expires": POLICY["expires"], "reminders": False}
    assert api.patch(path, headers=h, json=change).status_code == 200
    assert api.patch(path, headers=h, json=change).status_code == 409
    assert not api.get(NOTICES).json()["items"]
    for revision, choice in enumerate(["interested", "decline", "unset"]):
        data = {"revision": revision, "preference": choice}
        assert api.patch(DONATE, headers=h, json=data).status_code == 200
        assert api.patch(DONATE, headers=h, json=data).status_code == 409
        assert api.get(URL).json()["donation"] == {
            "preference": choice,
            "revision": revision + 1,
        }
    assert (
        api.patch(
            DONATE, headers=h, json={"preference": "registered", "revision": 3}
        ).status_code
        == 422
    )


def test_claim_isolation(api, monkeypatch):
    monkeypatch.setattr(storage, "scan", lambda *_: "ready")
    p = create(api)
    one = upload(api, p, sample()).json()
    two = upload(api, p, sample(color="red")).json()
    policy = api.post(URL, headers=match(p), json=POLICY).json()["id"]
    path = URL + "/" + policy + "/claims"
    body = {"reference": "DEMO-CLAIM", "documents": [one["job_id"], two["job_id"]]}
    assert (
        api.post(
            path, headers=match(p), json=body | {"documents": [one["job_id"]] * 2}
        ).status_code
        == 422
    )
    result = api.post(path, headers=match(p), json=body)
    assert result.status_code == 201, result.text
    claim = "/api/v1/insurance/claims/" + result.json()["id"]
    stage = {"revision": 1, "stage": "review"}
    assert api.patch(claim, headers=match(p), json=stage).status_code == 200
    assert api.patch(claim, headers=match(p), json=stage).status_code == 409
    saved = dict(api.cookies)
    api.cookies.clear()
    other = create(api)
    h = match(other)
    assert api.get(URL).json()["policies"] == []
    assert api.get(URL).json()["claims"] == []
    assert api.post(path, headers=h, json=body).status_code == 404
    assert api.patch(claim, headers=h, json=stage | {"revision": 2}).status_code == 409
    own = api.post(URL, headers=h, json=POLICY).json()["id"]
    assert api.post(URL + "/" + own + "/claims", headers=h, json=body).status_code == 404
    api.cookies.clear()
    api.cookies.update(saved)
    assert len(api.get(URL).json()["claims"][0]["documents"]) == 2
    assert api.delete(ROOT + "/" + one["id"], headers=match(p)).status_code == 202
    monkeypatch.setattr(storage, "scan", lambda *_: "blocked")
    assert upload(api, p, sample(color="blue"), two["id"]).status_code == 202
    current = api.get(URL).json()
    assert not current["documents"]
    assert current["claims"][0]["documents"] == [None, None]
    assert api.post(path, headers=match(p), json=body).status_code == 404


def test_audit_rollback(api, monkeypatch):
    p = create(api)
    original = Auth.query

    def fail(self, statement, **params):
        if "INSERT INTO medivault.auth_events" in statement:
            raise OperationalError("offline", {}, Exception())
        return original(self, statement, **params)

    with monkeypatch.context() as patch:
        patch.setattr(Auth, "query", fail)
        assert api.post(URL, headers=match(p), json=POLICY).status_code == 503
        assert api.get(URL).status_code == 503
    assert not api.get(URL).json()["policies"]
