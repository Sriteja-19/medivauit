from io import BytesIO
from uuid import uuid4

import pytest
from PIL import Image
from pypdf import PdfWriter
from sqlalchemy import text

from app.modules import storage
from app.modules.validate_file import validate
from tests.test_auth import api as api
from tests.test_patients import ME, create, match

ROOT = "/api/v1/records"


def sample(fmt="PNG", color="teal"):
    stream = BytesIO()
    if fmt == "PDF":
        pdf = PdfWriter()
        pdf.add_blank_page(width=120, height=120)
        pdf.write(stream)
    else:
        Image.new("RGB", (32, 32), color).save(stream, fmt)
    return stream.getvalue()


def upload(client, p, data, record=None, key=None, name="test.png", mime="image/png"):
    fields = {
        "title": "Synthetic report",
        "category": "Lab report",
        "occurred_on": "2026-01-01",
    }
    if record:
        fields["record_id"] = record
    return client.post(
        ROOT,
        headers={**match(p), "Idempotency-Key": str(key or uuid4())},
        files={"file": (name, data, mime)},
        data=fields,
    )


@pytest.mark.parametrize(
    ("fmt", "mime"), [("PNG", "image/png"), ("JPEG", "image/jpeg"), ("PDF", "application/pdf")]
)
def test_structures(fmt, mime):
    assert validate(sample(fmt), mime)
    assert not validate(b"incomplete", mime)


def test_scanner_unavailable(monkeypatch, tmp_path):
    monkeypatch.setattr(storage, "SCANNER", tmp_path / "missing.exe")
    assert storage.scan(sample(), "image/png") == "blocked"


def test_private_history(api, monkeypatch):
    monkeypatch.setattr(storage, "scan", lambda *_: "ready")
    assert api.get(ROOT).status_code == 401
    p = create(api)
    data = sample()
    key = uuid4()
    first = upload(api, p, data, key=key)
    assert first.status_code == 202, first.text
    rid, vid = first.json()["id"], first.json()["job_id"]
    route = ROOT + "/" + rid
    content = route + "/versions/" + vid + "/content"
    assert upload(api, p, data, key=key).json()["job_id"] == vid
    other = sample(color="red")
    assert upload(api, p, other, key=key).status_code == 409
    assert upload(api, p, data).status_code == 409
    assert upload(api, p, other, rid).status_code == 202
    history = api.get(route).json()["versions"]
    assert [v["number"] for v in history] == [2, 1]
    assert api.get(ME + "/timeline").json()["items"][0]["id"] == rid
    response = api.get(content)
    assert response.content == data and response.headers["cache-control"] == "no-store"
    assert "attachment" in response.headers["content-disposition"]
    assert (
        api.app.state.engine.scalar(
            text("SELECT payload FROM medivault.record_versions WHERE id=:id"), {"id": vid}
        )
        != data
    )
    cookies = dict(api.cookies)
    api.cookies.clear()
    q = create(api)
    assert api.get(ROOT).json()["items"] == []
    assert api.get(ROOT + "/activity").json()["items"] == []
    assert api.get(content).status_code == 404
    assert api.get(route).status_code == 404
    assert api.delete(route, headers=match(q)).status_code == 404
    assert upload(api, q, other, rid).status_code == 404
    assert upload(api, q, data).status_code == 202
    api.cookies.clear()
    api.cookies.update(cookies)
    assert api.delete(route, headers=match(p)).status_code == 202
    assert api.get(content).status_code == 404
    assert api.get(route).status_code == 404
    assert api.get(ME + "/timeline").json()["items"] == []
    assert upload(api, p, data, key=key).status_code == 404
    actions = {i["action"] for i in api.get(ROOT + "/activity").json()["items"]}
    assert {"uploaded", "ready", "downloaded", "deletion requested"} <= actions


def test_fail_closed(api, monkeypatch):
    p = create(api)
    assert upload(api, p, b"").status_code == 422
    assert upload(api, p, b"x" * (storage.LIMIT + 1)).status_code == 413
    assert upload(api, p, sample(), name="test.jpg").status_code == 415
    monkeypatch.setattr(storage, "scan", lambda *_: "blocked")
    result = upload(api, p, sample()).json()
    route = ROOT + "/" + result["id"]
    version = route + "/versions/" + result["job_id"]
    assert api.get(version + "/content").status_code == 409
    assert api.get(route).json()["versions"][0]["state"] == "blocked"
    assert api.get(ME + "/timeline").json()["items"] == []
    monkeypatch.setattr(storage, "scan", lambda *_: "rejected")
    assert api.post(version + "/retry", headers=match(p)).status_code == 202
    assert api.get(route).json()["versions"][0]["state"] == "rejected"
    assert api.get(version + "/content").status_code == 409
    assert api.post(version + "/retry", headers=match(p)).status_code == 404
    assert api.get(ME + "/timeline").json()["items"] == []


def test_pending_and_audit_outage(api, monkeypatch):
    from sqlalchemy.exc import OperationalError

    from app.modules import vault
    from app.modules.auth import Auth

    p = create(api)
    with monkeypatch.context() as hold:
        hold.setattr(vault, "process", lambda *_: None)
        item = upload(api, p, sample()).json()
    route = ROOT + "/" + item["id"] + "/versions/" + item["job_id"]
    assert api.get(route + "/content").status_code == 409
    assert api.get(ME + "/timeline").json()["items"] == []
    monkeypatch.setattr(storage, "scan", lambda *_: "ready")
    assert api.post(route + "/retry", headers=match(p)).status_code == 202
    original = Auth.query

    def outage(self, statement, **params):
        if "INSERT INTO medivault.record_events" in statement:
            raise OperationalError("private", {}, Exception("private"))
        return original(self, statement, **params)

    monkeypatch.setattr(Auth, "query", outage)
    result = api.get(route + "/content")
    assert result.status_code == 503 and "content-disposition" not in result.headers
    assert "private" not in result.text


def test_checksum_mismatch():
    data = sample()
    with pytest.raises(OSError):
        storage.verified(storage.envelope(data), bytes(32))


def test_early_denials_are_audited(api, monkeypatch):
    from app.modules.auth import Auth

    profile = create(api)
    observed = []
    original = Auth.query

    def observe(self, statement, **params):
        result = original(self, statement, **params)
        if "INSERT INTO medivault.auth_events" in statement:
            observed.append((params["operation"], params["outcome"]))
        return result

    monkeypatch.setattr(Auth, "query", observe)
    assert upload(api, profile, sample(), name="bad.exe").status_code == 415
    assert api.get(ROOT + "/invalid").status_code == 422
    assert api.post(ROOT, headers={"Origin": "https://foreign.invalid"}).status_code == 403
    api.cookies.clear()
    assert upload(api, profile, sample()).status_code == 401
    assert observed == [
        ("upload", 415),
        ("record_detail", 422),
        ("upload", 403),
        ("upload", 401),
    ]


def test_reject_mismatched_content_and_encrypted_pdf():
    assert not validate(sample(), "application/pdf")
    assert not validate(sample("JPEG"), "image/png")
    pdf = PdfWriter()
    pdf.add_blank_page(width=120, height=120)
    pdf.encrypt("synthetic")
    stream = BytesIO()
    pdf.write(stream)
    assert not validate(stream.getvalue(), "application/pdf")
