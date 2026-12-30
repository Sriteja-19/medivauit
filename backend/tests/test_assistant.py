"""Validate model output boundaries without requiring an inference runtime."""

import pytest

from app.ai.assistant import answer, guarded
from pilot_assistant import cases, extra_cases


def forbidden(*args):
    pytest.fail("Unexpected inference")


def test_blocked_and_conflicts():
    for question, pages, expected, status in [*cases(), *extra_cases()]:
        if status == "answered":
            continue
        result = answer(question, pages, forbidden)
        assert result["status"] == status
        assert [(r["field"], r["value"], r["page"]) for r in result["facts"]] == expected
        assert bool(result["conflicts"]) == (status == "conflict")


@pytest.mark.parametrize(
    "output",
    [
        {"id": True},
        {"id": 3},
        {"id": 0},
        {"id": -1},
        {"id": 2, "answer": "unsupported"},
        None,
        {"ids": [2]},
    ],
)
def test_refuse_invalid_evidence(output):
    question, pages, _, _ = next(cases())
    assert answer(question, pages, lambda *_: output)["status"] == "abstained"


def test_summary_cannot_drop_or_add_citations():
    pages = next(cases())[1]
    for ids in ([1], [1, 2, 3, 4, 5], [1, 2, 3, 3], [1, 2, 3, 4, 4]):
        assert (
            answer("Summary", pages, lambda *_, ids=ids: {"ids": ids})["status"] == "abstained"
        )


def test_changed_revision():
    first = next(cases())[1]
    revised = [first[0] | {"revision": 1}, first[1]]
    snapshots = iter([(1, first), (1, revised)])
    with pytest.raises(PermissionError):
        guarded("Show providers", lambda: next(snapshots), lambda *_: {"id": 2})


def test_distinct_ids():
    from pilot_assistant import pages

    result = answer("Report ID", pages("Reference: AB", "Reference: ab"), forbidden)
    assert result["conflicts"] == ["reference"]
    assert len(result["facts"]) == 2
