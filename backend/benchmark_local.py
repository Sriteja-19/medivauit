"""Explicit serial measurements via pytest. Synthetic inputs, no production target."""

import math
from statistics import median
from time import perf_counter

from app.ai import reader
from tests.test_auth import api as api
from tests.test_extraction import EXPECTED, document, scan
from tests.test_patients import ME
from tests.test_search import evaluate, query
from tests.test_search import indexed as indexed
from tests.test_vault import ROOT


def measure(name, request, check, count=20):
    check(request())
    samples = []
    for _ in range(count):
        start = perf_counter()
        result = request()
        samples.append((perf_counter() - start) * 1000)
        check(result)
    samples.sort()
    print(
        name,
        count,
        "median/p95 ms",
        round(median(samples), 3),
        round(samples[math.ceil(count * 0.95) - 1], 3),
        flush=True,
    )


def test_timing(api, indexed):
    p, item, path = indexed

    def private(response):
        assert response.status_code == 200
        assert response.headers["cache-control"] == "no-store"

    def search(response):
        private(response)
        assert response.json()["items"][0]["version_id"] == item["job_id"]

    def download(response):
        private(response)
        assert response.content == document()

    def denied(response):
        assert response.status_code == 403 and "Cedar" not in response.text
        assert response.headers["cache-control"] == "no-store"

    measure("profile", lambda: api.get(ME), private)
    measure("vault", lambda: api.get(ROOT), private)
    measure("download", lambda: api.get(path + "/content"), download)
    measure("search", lambda: query(api, p), search)
    measure("operator denial", lambda: api.get("/api/v1/admin/events"), denied)


def test_rank():
    for mode in ("keyword", "vector", "hybrid"):
        scores, ms = evaluate(mode)
        print(mode, "recall precision MRR mean_ms", *scores, round(ms, 3))
        if mode == "hybrid":
            assert scores[0] >= 0.90 and scores[2] >= 0.80


def test_reader():
    for mime, data in [
        ("image/png", scan("PNG")),
        ("image/jpeg", scan("JPEG")),
        ("application/pdf", document(True)),
    ]:
        start = perf_counter()
        result = reader.extract(data, mime)
        print(mime, len(result), "pages seconds", round(perf_counter() - start, 3), flush=True)
        assert all(p["fields"] == EXPECTED for p in result)
        assert len(result) == (2 if mime == "application/pdf" else 1)
