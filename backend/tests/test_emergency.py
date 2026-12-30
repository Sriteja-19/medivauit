"""Synthetic cases with the reviewed memberships from consent integration tests."""

from uuid import uuid4

import pytest
from sqlalchemy.exc import OperationalError

from app.modules.auth import Auth
from app.modules.emergency import decision
from tests.test_auth import api as api
from tests.test_consents import encounter as encounter
from tests.test_hospitals import switch

ROOT = "/api/v1/emergency"
START = ROOT + "/requests"


def drill(hospital, **changes):
    return dict(
        {
            "hospital": hospital,
            "attempt": str(uuid4()),
            "scenario": "arrival",
            "reason": "unresponsive",
            "proof": "BAND-42",
        },
        **changes,
    )


@pytest.mark.parametrize(
    ("case", "result"),
    [
        ("arrival", "allowed"),
        ("private", "allowed"),
        ("duplicate_phone", "weak_match"),
        ("consent", "normal_consent"),
        ("refusal", "prohibited"),
        ("unknown", "unknown_policy"),
        ("unexpected", "unknown_policy"),
        ("disabled", "disabled"),
        ("audit_outage", "audit_unavailable"),
        ("clock_outage", "expiry_unavailable"),
    ],
)
def test_decisions(case, result):
    assert decision(case, "BAND-42", "unresponsive")[1] == result
    assert decision(case, "", "unresponsive")[1] == "weak_match"
    assert decision(case, "BAND-42", "routine")[1] in ("invalid_reason", "weak_match")


def test_review(api, encounter):
    _, admin, doctor, context, foreign = encounter
    hid = context["hospital"]
    scope = {"hospital": hid}
    body = drill(hid)
    assert api.post(START, json=drill(foreign)).status_code == 403
    assert api.post(START, json=drill(hid, patient_id=str(uuid4()))).status_code == 422
    result = api.post(START, json=body)
    assert result.status_code == 201, result.text
    assert result.json()["notice"] and "summary" not in result.json()
    assert api.post(START, json=body).status_code == 409
    base = START + "/" + result.json()["id"]
    history = ROOT + "/history/" + hid
    verdict = dict(scope, outcome="escalated")
    assert api.get(history).status_code == 403
    assert api.post(base + "/reviews", json=verdict).status_code == 403
    switch(api, admin)
    assert api.post(START, json=drill(hid)).status_code == 403
    assert api.post(base + "/reviews", json=verdict).status_code == 403
    assert api.post(base + "/read", json=scope).status_code == 403
    switch(api, doctor)
    assert api.post(base + "/read", json={"hospital": foreign}).status_code == 403
    assert "summary" in api.post(base + "/read", json=scope).json()
    assert api.post(base + "/read", json=scope).status_code == 403
    switch(api, admin)
    assert api.post(base + "/reviews", json=verdict).status_code == 201
    assert api.post(base + "/reviews", json=verdict).status_code == 409
    row = api.get(history).json()["items"][0]
    assert row["opened"] and row["reviewed"] and row["outcome"] == "escalated"
    api.cookies.clear()
    assert api.get(history).status_code == 401


def test_fail_closed(api, encounter):
    _, admin, _, context, _ = encounter
    hid = context["hospital"]
    for case, status in [
        ("duplicate_phone", 403),
        ("refusal", 403),
        ("audit_outage", 503),
        ("clock_outage", 503),
        ("disabled", 403),
        ("consent", 201),
    ]:
        response = api.post(START, json=drill(hid, scenario=case))
        assert response.status_code == status
        assert "summary" not in response.json()
        if case == "consent":
            assert response.json()["expires"] is None
            path = START + "/" + response.json()["id"] + "/read"
            assert api.post(path, json={"hospital": hid}).status_code == 403
    assert api.post(START, json=drill(hid)).status_code == 429
    switch(api, admin)
    rows = api.get(ROOT + "/history/" + hid).json()["items"]
    assert len(rows) == 6 and all(not r["notice"] and r["closed"] for r in rows)


def test_expiry_and_rollback(api, encounter, monkeypatch):
    _, admin, _, context, _ = encounter
    hid = context["hospital"]
    assert api.post(START, json=drill(hid, proof="phone")).status_code == 403
    assert api.post(START, json=drill(hid, reason="routine")).status_code == 403
    for case in ("revoked", "unknown"):
        assert api.post(START, json=drill(hid, scenario=case)).status_code == 403
    grant = api.post(START, json=drill(hid, scenario="private")).json()
    assert not grant["notice"]
    path = START + "/" + grant["id"] + "/read"
    with monkeypatch.context() as patch:
        patch.setattr("app.modules.emergency.CASES", {"private": "revoked"})
        assert api.post(path, json={"hospital": hid}).status_code == 403
    original = Auth.query

    def outage(self, statement, **values):
        if "INSERT INTO medivault.auth_events" in statement:
            raise OperationalError("offline", {}, Exception())
        return original(self, statement, **values)

    with monkeypatch.context() as patch:
        patch.setattr(Auth, "query", outage)
        failed = api.post(path, json={"hospital": hid})
        assert failed.status_code == 503 and "summary" not in failed.json()
    with monkeypatch.context() as patch:
        patch.setattr("app.modules.auth.time.time", lambda: grant["expires"])
        assert api.post(path, json={"hospital": hid}).status_code == 403
        switch(api, admin)
        rows = api.get(ROOT + "/history/" + hid).json()["items"]
        assert all(r["closed"] and not r["opened"] for r in rows)
