"""Patient search. No caller-supplied patient scope, file locators or query logs."""

from datetime import date
from time import time
from typing import Literal

from fastapi import APIRouter, Depends, Request
from pydantic import Field

from app.ai import reader, search
from app.api.v1.endpoints.auth import Body, execute, guard
from app.api.v1.endpoints.extraction import current
from app.api.v1.endpoints.patients import owner
from app.api.v1.endpoints.records import AuditedRoute
from app.modules.auth import Denied

router = APIRouter(
    prefix="/records",
    tags=["Vault search"],
    dependencies=[Depends(guard)],
    route_class=AuditedRoute,
)


class Query(Body):
    query: str = Field(min_length=2, max_length=100)
    category: (
        Literal[
            "Lab report", "Prescription", "Radiology", "Discharge summary", "Bill", "Insurance"
        ]
        | None
    ) = None
    after: date | None = None
    before: date | None = None
    mode: Literal["hybrid", "keyword", "vector"] = "hybrid"


def eligible(service, pid, body):
    return (
        service.query(
            """SELECT r.id AS record_id,r.title,r.category,r.occurred_on,
        v.id AS version_id,v.number,e.payload,
        (SELECT count(*) FROM medivault.page_corrections c
         WHERE c.version_id=v.id AND c.pipeline=e.pipeline) AS edits
        FROM medivault.records r JOIN LATERAL (
            SELECT id,number,state FROM medivault.record_versions
            WHERE record_id=r.id AND patient_id=:pid ORDER BY number DESC LIMIT 1
        ) v ON v.state='ready'
        JOIN medivault.extractions e ON e.version_id=v.id AND e.pipeline=:pipe
        WHERE r.patient_id=:pid AND r.deleted_at IS NULL
        AND (CAST(:category AS text) IS NULL OR r.category=:category)
        AND (CAST(:after AS date) IS NULL OR r.occurred_on>=:after)
        AND (CAST(:before AS date) IS NULL OR r.occurred_on<=:before)
        ORDER BY r.occurred_on DESC,r.id LIMIT 101 FOR SHARE OF r""",
            pid=pid,
            pipe=reader.PIPELINE,
            category=body.category,
            after=body.after,
            before=body.before,
        )
        .mappings()
        .all()
    )


def scope(rows):
    return [(r["version_id"], r["edits"]) for r in rows]


@router.post("/search")
def search_vault(request: Request, body: Query):
    def run(auth):
        pid = owner(auth, request)["patient_id"]
        auth.limit("search:" + str(pid), 30)
        tokens = search.tokens(body.query)
        if not 1 <= len(tokens) <= 8 or max(map(len, tokens)) > 64 or len("".join(tokens)) < 2:
            raise Denied(422)
        if body.after and body.before and body.after > body.before:
            raise Denied(422)
        rows = eligible(auth, pid, body)
        if len(rows) > 100:
            raise Denied(413)
        pages = []
        size = 0
        for row in rows:
            metadata = dict(row)
            payload = metadata.pop("payload")
            metadata.pop("edits")
            result = current(auth, row["version_id"], payload)
            for page in result["pages"]:
                size += len(page["text"])
                if size > 500000 or len(pages) >= 1000:
                    raise Denied(413)
                pages.append(
                    metadata | {k: page[k] for k in ("text", "revision", "page", "method")}
                )
        hits = search.rank(body.query, pages, body.mode)
        auth.now = int(time())
        if owner(auth, request)["patient_id"] != pid or scope(
            eligible(auth, pid, body)
        ) != scope(rows):
            raise Denied(409)
        return {
            "items": hits,
            "documents": len(rows),
            "pipeline": reader.PIPELINE,
            "ranker": search.RANKER,
        }

    return execute(request, run)
