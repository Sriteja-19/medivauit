"""Synthetic retrieval benchmark and patient scope regression tests."""

from time import perf_counter
from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import OperationalError

from app.ai import search
from app.modules import storage
from app.modules.auth import Auth
from tests.test_auth import api as api
from tests.test_extraction import document
from tests.test_patients import create, match
from tests.test_vault import ROOT, sample, upload

URL = ROOT + "/search"
CORPUS = [
    "Lab report Cedar Clinic haemoglobin panel 14528",
    "Lab report Cedar Clinic platelet count 14529",
    "Radiology Lake Imaging chest radiograph 2026",
    "Prescription River Hospital dermatology followup",
    "Discharge summary River Hospital cardiology ward",
    "Insurance policy renewal Indigo plan 99001",
    "Hospital bill Rose Centre receipt 99002",
    "Lab report Cedar Clinic cholesterol profile",
    "Radiology North Centre ultrasound abdomen",
    "Prescription Rose Centre outpatient pharmacy",
    "Lab report Lake Clinic glucose fasting",
    "Discharge summary Willow Hospital orthopaedic unit",
    "Insurance claim Indigo plan radiology reimbursement 99003",
    "Lab report North Clinic thyroid panel",
    "Invoice pharmacy supplies Lake Centre 14520",
    "Hospital bill River Hospital consultation 14521",
]
QUERIES = [
    ("Cedar Clinic", {0, 1, 7}),
    ("platelet count", {1}),
    ("14528", {0}),
    ("chest imaging", {2}),
    ("river prescription", {3}),
    ("discharge summary", {4, 11}),
    ("renewal", {5}),
    ("hospital bill", {6, 15}),
    ("abdomEn", {8}),
    ("pharmacy", {9, 14}),
    ("Lake Clinic", {10}),
    ("indigo plan", {5, 12}),
    ("claim 99003", {12}),
    ("North thyroid", {13}),
    ("haemoglobn", {0}),
    ("cholestrol", {7}),
    ("radiograh", {2}),
    ("ultrasond", {8}),
    ("dermatolgy", {3}),
    ("orthopedic", {11}),
]


def evaluate(mode):
    pages = [{"version_id": i, "page": 1, "text": value} for i, value in enumerate(CORPUS)]
    recalls = []
    precisions = []
    ranks = []
    start = perf_counter()
    for query, expected in QUERIES:
        ids = [r["version_id"] for r in search.rank(query, pages, mode)]
        hits = len(expected.intersection(ids[:3]))
        recalls.append(hits / len(expected))
        precisions.append(hits / 3)
        ranks.append(next((1 / i for i, key in enumerate(ids, 1) if key in expected), 0))
    latency = (perf_counter() - start) * 1000 / len(QUERIES)
    return tuple(sum(values) / len(values) for values in (recalls, precisions, ranks)), latency


def test_benchmark():
    for mode in ("keyword", "vector", "hybrid"):
        scores, latency = evaluate(mode)
        print(mode, scores, latency)
        if mode == "hybrid":
            assert scores[0] >= 0.9 and scores[2] >= 0.8


def test_page_boundaries():
    pages = [
        {"page": 1, "version_id": 1, "text": "alpha " * 77 + "overlap marker " + "beta " * 130},
        {"page": 2, "version_id": 1, "text": "gamma 12345"},
    ]
    result = search.rank("overlap marker", pages)
    assert len(result) == 1
    hit = result[0]
    assert hit["excerpt"] == pages[0]["text"][hit["start"] : hit["end"]]
    assert not search.rank("beta gamma", pages)
    assert not search.rank("12346", pages)
    digits = [{"page": 1, "version_id": 1, "text": "x" * 379 + "912345 " + "a" * 600}]
    assert not search.rank("12345", digits)
    assert not search.rank("overlp", pages, "keyword")
    assert search.rank("overlp", pages)[0]["match"] == "approximate"


@pytest.fixture
def indexed(api, monkeypatch):
    monkeypatch.setattr(storage, "scan", lambda *_: "ready")
    p = create(api)
    item = upload(api, p, document(), name="test.pdf", mime="application/pdf").json()
    path = ROOT + "/" + item["id"] + "/versions/" + item["job_id"]
    assert api.post(path + "/extract", headers=match(p)).status_code == 200
    return p, item, path


def query(api, p, term="Cedar", **extra):
    return api.post(URL, json={"query": term, **extra}, headers=match(p))


def test_search_scope(api, indexed):
    p, item, path = indexed
    response = query(api, p)
    assert response.status_code == 200, response.text
    assert response.headers["cache-control"] == "no-store"
    hit = response.json()["items"][0]
    assert hit["version_id"] == item["job_id"] and hit["revision"] == 0
    assert hit["page"] == 1 and "Cedar" in hit["excerpt"]
    assert not query(api, p, category="Bill").json()["items"]
    assert not query(api, p, after="2026-01-02").json()["items"]
    assert query(api, p, before="2026-01-01").json()["items"]
    for extra in (
        {"patient_id": str(uuid4())},
        {"mode": "admin"},
        {"after": "2026-12-31", "before": "2026-01-01"},
    ):
        assert query(api, p, **extra).status_code == 422
    assert query(api, p, "   ").status_code == 422
    assert api.post(URL, json={"query": "Cedar"}).status_code == 412
    cookies = dict(api.cookies)
    api.cookies.clear()
    assert query(api, p).status_code == 401
    other = create(api)
    assert query(api, other).json()["documents"] == 0
    api.cookies.clear()
    api.cookies.update(cookies)
    patch = {"page": 1, "revision": 0, "text": "Provider: Lake Clinic"}
    assert api.post(path + "/corrections", headers=match(p), json=patch).status_code == 200
    assert not query(api, p).json()["items"]
    assert query(api, p, "Lake").json()["items"][0]["revision"] == 1
    assert api.delete(ROOT + "/" + item["id"], headers=match(p)).status_code == 202
    assert not query(api, p, "Lake").json()["items"]


def test_newer_version_suppresses_previous(api, indexed, monkeypatch):
    p, item, _ = indexed
    assert query(api, p).json()["items"]
    assert upload(api, p, sample(), item["id"]).status_code == 202
    assert not query(api, p).json()["items"]
    monkeypatch.setattr(storage, "scan", lambda *_: "blocked")
    assert upload(api, p, sample(color="red"), item["id"]).status_code == 202
    assert not query(api, p).json()["items"]


def test_session_lost_during_ranking(api, indexed, monkeypatch):
    p, _, _ = indexed
    rank = search.rank

    def revoke(*args):
        result = rank(*args)
        api.app.state.engine.execute(
            text("""UPDATE medivault.user_sessions SET revoked=true
            WHERE user_id=(SELECT user_id FROM medivault.patients WHERE id=:pid)"""),
            {"pid": p["patient_id"]},
        )
        return result

    monkeypatch.setattr(search, "rank", revoke)
    result = query(api, p)
    assert result.status_code == 401 and "Cedar" not in result.text


def test_search_audit_failure(api, indexed, monkeypatch):
    p, _, _ = indexed
    original = Auth.query

    def fail(self, statement, **params):
        if "INSERT INTO medivault.auth_events" in statement:
            raise OperationalError("offline", {}, Exception())
        return original(self, statement, **params)

    monkeypatch.setattr(Auth, "query", fail)
    result = query(api, p)
    assert result.status_code == 503 and "Cedar" not in result.text
