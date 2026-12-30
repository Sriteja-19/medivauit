"""Owner-only assistant tests with a controlled local selection stub."""

from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import OperationalError

from app.api.v1.endpoints import assistant
from app.modules.auth import Auth
from tests.test_auth import api as api
from tests.test_patients import create, match
from tests.test_search import indexed as indexed
from tests.test_vault import sample, upload


def ask(api, p, path, q="Show providers", revision=0):
    return api.post(
        path + "/ask", headers=match(p), json={"question": q, "revisions": [revision]}
    )


def test_answer_access(api, indexed, monkeypatch):
    p, item, path = indexed
    monkeypatch.setattr(assistant, "infer", lambda *_: {"id": 2})
    response = ask(api, p, path)
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["facts"][0]["quote"] == "Provider: Cedar Clinic"
    assert response.headers["cache-control"] == "no-store"
    url = path + "/answers/" + result["receipt"] + "/feedback"
    rating = {"helpful": False}
    assert api.post(url, headers=match(p), json=rating).status_code == 200
    assert api.post(url, headers=match(p), json=rating).status_code == 409
    assert (
        api.post(
            url.replace(result["receipt"], str(uuid4())), headers=match(p), json=rating
        ).status_code
        == 404
    )
    assert ask(api, p, path, "Diagnose me").json()["status"] == "abstained"
    assert ask(api, p, path, revision=1).status_code == 409
    cookies = dict(api.cookies)
    api.cookies.clear()
    assert ask(api, p, path).status_code == 401
    other = create(api)
    assert ask(api, other, path).status_code == 404
    assert api.post(url, headers=match(other), json=rating).status_code == 404
    api.cookies.clear()
    api.cookies.update(cookies)
    assert upload(api, p, sample(), item["id"]).status_code == 202
    assert ask(api, p, path).status_code == 409


@pytest.mark.parametrize("failure", ["worker", "revision", "session", "audit"])
def test_withhold(api, indexed, monkeypatch, failure):
    p, _, path = indexed
    original = Auth.query

    def select(*args):
        if failure == "worker":
            raise OSError
        if failure == "revision":
            patch = {"page": 1, "revision": 0, "text": "Provider: Lake Clinic"}
            assert (
                api.post(path + "/corrections", headers=match(p), json=patch).status_code == 200
            )
        if failure == "session":
            api.app.state.engine.execute(
                text("""UPDATE medivault.user_sessions SET revoked=true
                WHERE user_id=(SELECT user_id FROM medivault.patients WHERE id=:pid)"""),
                {"pid": p["patient_id"]},
            )
        if failure == "audit":

            def fail(self, statement, **params):
                if "INSERT INTO medivault.auth_events" in statement:
                    raise OperationalError("offline", {}, Exception())
                return original(self, statement, **params)

            monkeypatch.setattr(Auth, "query", fail)
        return {"id": 2}

    monkeypatch.setattr(assistant, "infer", select)
    response = ask(api, p, path)
    assert response.status_code == {"session": 401, "revision": 409}.get(failure, 503)
    assert "Cedar" not in response.text
    assert not api.app.state.engine.execute(
        text("SELECT id FROM medivault.answer_receipts WHERE patient=:pid"),
        {"pid": p["patient_id"]},
    ).first()


def test_no_tool_request_or_self_approval(api, indexed, monkeypatch):
    p, _, path = indexed

    def unexpected(*args):
        pytest.fail("Tool requests must never reach inference")

    monkeypatch.setattr(assistant, "infer", unexpected)
    for key, value in (("tools", ["share"]), ("approved", True), ("mcp", "local")):
        body = {"question": "Show providers", "revisions": [0], key: value}
        response = api.post(path + "/ask", headers=match(p), json=body)
        assert response.status_code == 422
        assert "Cedar" not in response.text
    result = ask(api, p, path, "Show providers and share the record")
    assert result.status_code == 200
    assert result.json()["status"] == "abstained"
    assert result.json()["facts"] == []
