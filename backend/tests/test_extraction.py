"""Local OCR and digital extraction with labeled fictional pages."""

from io import BytesIO

import pytest
from PIL import Image, ImageDraw, ImageFont
from pypdf import PdfReader, PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from app.ai import reader
from app.modules import storage
from tests.test_auth import api as api
from tests.test_patients import create, match
from tests.test_vault import ROOT, sample, upload

LABEL = "Lab report\nProvider: Cedar Clinic\nDate: 2026-01-25\nReport ID: 12345"
EXPECTED = {
    "category": "Lab report",
    "provider": "Cedar Clinic",
    "date": "2026-01-25",
    "reference": "12345",
}


def scan(fmt):
    image = Image.new("RGB", (1200, 600), "white")
    draw = ImageDraw.Draw(image)
    draw.multiline_text(
        (70, 70), LABEL, fill="black", font=ImageFont.truetype("arial.ttf", 48), spacing=20
    )
    stream = BytesIO()
    image.save(stream, fmt, quality=96)
    return stream.getvalue()


def document(mixed=False):
    pdf = PdfWriter()
    page = pdf.add_blank_page(width=600, height=800)
    font = DictionaryObject(
        {
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        }
    )
    page[NameObject("/Resources")] = DictionaryObject(
        {NameObject("/Font"): DictionaryObject({NameObject("/F1"): pdf._add_object(font)})}
    )
    stream = DecodedStreamObject()
    stream.set_data(
        (
            "BT /F1 18 Tf 20 740 Td 24 TL "
            + " ".join(f"({line}) Tj T*" for line in LABEL.splitlines())
            + " ET"
        ).encode()
    )
    page[NameObject("/Contents")] = pdf._add_object(stream)
    if mixed:
        pdf.add_page(PdfReader(BytesIO(scan("PDF"))).pages[0])
    output = BytesIO()
    pdf.write(output)
    return output.getvalue()


@pytest.mark.parametrize("fmt", ["PNG", "JPEG"])
def test_images(fmt):
    page = reader.extract(scan(fmt), "image/" + fmt.lower())[0]
    assert page["fields"] == EXPECTED
    assert page["score"] > 0 and page["method"] == "ocr"


def test_mixed_document():
    pages = reader.extract(document(True), "application/pdf")
    assert [(p["page"], p["method"]) for p in pages] == [(1, "digital"), (2, "ocr")]
    assert all(p["fields"] == EXPECTED for p in pages), pages


def test_abstain():
    assert not any(
        reader.fields("Lab report Bill\nDate: 2026-02-31\nProvider: A\nProvider: B").values()
    )
    assert reader.extract(sample(), "image/png")[0]["score"] is None


def test_history(api, monkeypatch):
    monkeypatch.setattr(storage, "scan", lambda *_: "ready")
    p = create(api)
    data = document()
    record = upload(api, p, data, name="test.pdf", mime="application/pdf").json()
    base = ROOT + "/" + record["id"]
    path = base + "/versions/" + record["job_id"]
    url = path + "/extract"
    correct = path + "/corrections"
    headers = match(p)
    first = api.post(url, headers=headers)
    assert first.status_code == 200, first.text
    page = first.json()["pages"][0]
    assert page["fields"] == EXPECTED
    patch = {"page": 1, "revision": 0, "text": "Provider: Lake Clinic\n" + "X" * 300}
    assert api.post(correct, headers=headers, json=dict(patch, page=2)).status_code == 404
    result = api.post(correct, headers=headers, json=patch)
    assert result.status_code == 200, result.text
    changed = result.json()["pages"][0]
    assert changed["fields"]["provider"] == "Lake Clinic"
    assert changed["original"] == page["text"] and changed["revision"] == 1
    assert api.post(correct, headers=headers, json=patch).status_code == 409
    monkeypatch.setattr(reader, "extract", lambda *_: pytest.fail("cached"))
    assert api.post(url, headers=headers).json() == result.json()
    assert api.get(path + "/content").content == data
    cookies = dict(api.cookies)
    api.cookies.clear()
    assert api.post(url, headers=headers).status_code == 401
    q = create(api)
    assert api.post(url, headers=match(q)).status_code == 404
    assert api.post(correct, headers=match(q), json=patch).status_code == 404
    api.cookies.clear()
    api.cookies.update(cookies)
    assert api.delete(base, headers=headers).status_code == 202
    assert api.post(url, headers=headers).status_code == 404
    assert api.post(correct, headers=headers, json=patch).status_code == 404


def test_failure_retry(api, monkeypatch):
    p = create(api)
    monkeypatch.setattr(storage, "scan", lambda *_: "blocked")

    def send(data):
        item = upload(api, p, data).json()
        url = ROOT + "/" + item["id"] + "/versions/" + item["job_id"] + "/extract"
        return lambda: api.post(url, headers=match(p))

    assert send(sample())().status_code == 409
    monkeypatch.setattr(storage, "scan", lambda *_: "ready")
    attempt = send(scan("PNG"))
    with monkeypatch.context() as patch:
        patch.setattr(reader, "ENGINE", reader.HERE / "absent")
        assert attempt().status_code == 503
    assert attempt().json()["pages"][0]["fields"] == EXPECTED
