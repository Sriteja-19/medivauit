"""Run parsing outside the database transaction. Recheck access on publication."""

import json
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import Field
from sqlalchemy.exc import SQLAlchemyError

from app.ai import reader
from app.api.v1.endpoints.auth import Body, execute, guard
from app.api.v1.endpoints.patients import owner
from app.api.v1.endpoints.records import AuditedRoute
from app.database import transaction
from app.modules import storage, vault
from app.modules.auth import Auth, Denied

router = APIRouter(
    prefix="/records/{rid}/versions/{vid}",
    tags=["Document review"],
    dependencies=[Depends(guard)],
    route_class=AuditedRoute,
)


class Correction(Body):
    page: int = Field(strict=True, ge=1, le=100)
    revision: int = Field(strict=True, ge=0, le=1000)
    text: str = Field(max_length=16000)


def source(auth, request, rid, vid):
    pid = owner(auth, request)["patient_id"]
    row = auth.query(
        """SELECT v.mime,v.checksum,v.payload,v.state,e.payload AS extracted
        FROM medivault.records r JOIN medivault.record_versions v ON r.id=v.record_id
        LEFT JOIN medivault.extractions e ON e.version_id=v.id AND e.pipeline=:pipe
        WHERE r.patient_id=:pid AND v.patient_id=:pid AND r.id=:rid AND v.id=:vid
        AND r.deleted_at IS NULL FOR SHARE OF r""",
        pid=pid,
        rid=rid,
        vid=vid,
        pipe=reader.PIPELINE,
    ).first()
    if not row:
        raise Denied(404)
    if row.state != "ready":
        raise Denied(409)
    return pid, row


def seal(vid, value):
    return storage.envelope(json.dumps([str(vid), reader.PIPELINE, value]).encode())


def unseal(vid, payload):
    identity, pipe, value = json.loads(storage.envelope(bytes(payload), True))
    if identity != str(vid) or pipe != reader.PIPELINE:
        raise OSError("Invalid result")
    return value


def current(auth, vid, payload):
    pages = unseal(vid, payload)
    for page in pages:
        page.update(revision=0, original=page["text"])
    rows = auth.query(
        """SELECT DISTINCT ON(page) page,revision,payload
        FROM medivault.page_corrections WHERE version_id=:vid AND pipeline=:pipe
        ORDER BY page,revision DESC""",
        vid=vid,
        pipe=reader.PIPELINE,
    )
    for row in rows:
        patch = unseal(vid, row.payload)
        if patch["page"] != row.page or patch["revision"] != row.revision:
            raise OSError("Invalid correction")
        page = pages[row.page - 1]
        page.update(patch, fields=reader.fields(patch["text"]))
    return {"version": vid, "pipeline": reader.PIPELINE, "pages": pages}


@router.post("/extract")
def extract_version(request: Request, rid: UUID, vid: UUID):
    try:
        with transaction(request.app.state.engine) as db:
            auth = Auth(db, request.app.state.settings.app_env)
            pid, row = source(auth, request, rid, vid)
            if row.extracted is None:
                auth.limit("extract:" + str(pid), 6)
    except Denied as exc:
        raise HTTPException(exc.status) from None
    except SQLAlchemyError:
        raise HTTPException(503) from None
    output = None
    if row.extracted is None:
        try:
            data = storage.verified(row.payload, row.checksum)
            output = reader.extract(data, row.mime)
        except OSError, ValueError:
            output = None

    def publish(service):
        patient, fresh = source(service, request, rid, vid)
        if patient != pid or fresh.checksum != row.checksum:
            raise Denied(409)
        payload = fresh.extracted
        if payload is None:
            if output is None:
                vault.event(service, pid, rid, vid, "extraction failed")
                raise Denied(503)
            payload = seal(vid, output)
            service.query(
                """INSERT INTO medivault.extractions(version_id,pipeline,payload)
                VALUES (:vid,:pipe,:data)""",
                vid=vid,
                pipe=reader.PIPELINE,
                data=payload,
            )
            vault.event(service, pid, rid, vid, "text extracted")
        else:
            vault.event(service, pid, rid, vid, "extraction viewed")
        return current(service, vid, payload)

    return execute(request, publish)


@router.post("/corrections")
def correct_page(request: Request, rid: UUID, vid: UUID, body: Correction):
    def save(auth):
        pid, row = source(auth, request, rid, vid)
        if not row.extracted:
            raise Denied(404)
        result = current(auth, vid, row.extracted)
        pages = result["pages"]
        if body.page > len(pages):
            raise Denied(404)
        page = pages[body.page - 1]
        if page["revision"] != body.revision:
            raise Denied(409)
        if page["text"] == body.text:
            return result
        if sum(len(p["text"]) for p in pages) - len(page["text"]) + len(body.text) > 120000:
            raise Denied(413)
        revision = body.revision + 1
        patch = {"revision": revision, "page": body.page, "text": body.text}
        auth.query(
            """INSERT INTO medivault.page_corrections
            (version_id,pipeline,page,revision,payload)
            VALUES (:vid,:pipe,:page,:revision,:payload)""",
            vid=vid,
            pipe=reader.PIPELINE,
            page=body.page,
            revision=revision,
            payload=seal(vid, patch),
        )
        vault.event(auth, pid, rid, vid, "page corrected")
        return current(auth, vid, row.extracted)

    return execute(request, save)
