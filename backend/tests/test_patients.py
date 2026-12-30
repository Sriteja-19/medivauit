from uuid import UUID, uuid4

from tests.test_auth import BASE, login, register
from tests.test_auth import api as api

ME = "/api/v1/patients/me"
CONTACT = {"name": "Demo Friend", "relationship": "Friend", "email": "demo@example.invalid"}


def match(profile):
    return {"If-Match": '"' + profile["version"] + '"'}


def create(client):
    client.login = f"{uuid4()}@example.invalid"
    register(client)
    assert login(client).status_code == 200
    result = client.get(ME)
    assert result.status_code == 200
    assert result.headers["cache-control"] == "no-store"
    return result.json()


def test_two_owners(api):
    first = create(api)
    first_cookies = dict(api.cookies)
    assert UUID(first["patient_id"]).version == 4
    assert api.get(ME + "/timeline").json() == {"patient_id": first["patient_id"], "items": []}
    data = {
        "display_name": "  Demo One  ",
        "birth_date": "2000-01-02",
        "city": "Sample",
        "mask_id": False,
        "date_style": "short",
    }
    saved = api.patch(ME, json=data, headers=match(first))
    assert saved.status_code == 200
    assert saved.json()["display_name"] == "Demo One"
    assert api.patch(ME, json=data, headers=match(first)).status_code == 412
    added = api.post(ME + "/contacts", headers=match(saved.json()), json=CONTACT)
    assert added.status_code == 201
    one = added.json()
    route = ME + "/contacts/" + one["contacts"][0]["id"]
    api.cookies.clear()
    second = create(api)
    assert second["patient_id"] != first["patient_id"]
    assert second["contacts"] == [] and second["display_name"] == ""
    assert api.get(ME + "/timeline").json() == {"patient_id": second["patient_id"], "items": []}
    assert api.get("/api/v1/patients/" + first["patient_id"]).status_code == 404
    assert api.patch(ME, json=data, headers=match(one)).status_code == 412
    assert api.patch(route, json=CONTACT, headers=match(second)).status_code == 404
    assert api.delete(route, headers=match(second)).status_code == 404
    assert (
        api.patch(ME, json={"display_name": "Demo Two"}, headers=match(second)).status_code
        == 200
    )
    api.cookies.clear()
    api.cookies.update(first_cookies)
    assert api.get(ME).json() == one
    assert api.post(ME + "/contacts", headers=match(one), json=CONTACT).status_code == 409
    new = api.patch(route, headers=match(one), json={**CONTACT, "name": "New Friend"}).json()
    assert new["contacts"][0]["name"] == "New Friend"
    removed = api.delete(route, headers=match(new))
    assert removed.json()["contacts"] == []
    assert api.get(ME).json() == removed.json()


def test_denials(api):
    assert api.get(ME).status_code == 401
    assert api.get(ME + "/timeline").status_code == 401
    assert api.patch(ME, json={"city": "Test"}).status_code == 401
    profile = create(api)
    headers = match(profile)
    for value in (
        {"patient_id": str(uuid4())},
        {"role": "staff"},
        {"birth_date": "2999-12-31"},
        {"mask_id": "false"},
        {},
    ):
        assert api.patch(ME, headers=headers, json=value).status_code == 422
    assert (
        api.post(
            ME + "/contacts", headers=headers, json={**CONTACT, "email": "demo@example.com"}
        ).status_code
        == 422
    )
    assert (
        api.patch(
            ME, headers={**headers, "Origin": "https://other.invalid"}, json={"city": "Denied"}
        ).status_code
        == 403
    )
    assert api.get(ME).json() == profile
    old = dict(api.cookies)
    assert api.post(BASE + "logout").status_code == 204
    api.cookies.update(old)
    assert api.get(ME).status_code == 401


def test_contact_limit_and_audit_failure(api, monkeypatch):
    from sqlalchemy.exc import OperationalError

    from app.modules.auth import Auth

    profile = create(api)
    for n in range(5):
        result = api.post(
            ME + "/contacts",
            headers=match(profile),
            json={**CONTACT, "email": f"{n}@test.invalid"},
        )
        assert result.status_code == 201
        profile = result.json()
    assert api.post(ME + "/contacts", headers=match(profile), json=CONTACT).status_code == 409
    original = Auth.query

    def fail(self, statement, **params):
        if "auth_events" in statement:
            raise OperationalError("private", {}, Exception("private"))
        return original(self, statement, **params)

    with monkeypatch.context() as patch:
        patch.setattr(Auth, "query", fail)
        assert api.get(ME).status_code == 503
        assert api.patch(ME, headers=match(profile), json={"city": "Test"}).status_code == 503
    assert api.get(ME).json() == profile
