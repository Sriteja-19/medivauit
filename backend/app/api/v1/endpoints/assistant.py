"""Single-document synthetic assistant. Never hold a transaction during inference."""

from threading import Lock
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import Field
from sqlalchemy.exc import SQLAlchemyError

from app.ai.assistant import answer
from app.ai.local_model import Worker
from app.api.v1.endpoints.auth import Body, execute, guard
from app.api.v1.endpoints.extraction import current, source
from app.api.v1.endpoints.records import AuditedRoute
from app.database import transaction
from app.modules.auth import Auth, Denied

router = APIRouter(
    prefix="/records/{rid}/versions/{vid}",
    tags=["Document assistant"],
    dependencies=[Depends(guard)],
    route_class=AuditedRoute,
)
slot = Lock()


class Question(Body):
    question: str = Field(min_length=1, max_length=160)
    revisions: list[int] = Field(min_length=1, max_length=100)


class Rating(Body):
    helpful: bool = Field(strict=True)


def snapshot(auth, request, rid, vid):
    pid, row = source(auth, request, rid, vid)
    latest = auth.query(
        """SELECT id FROM medivault.record_versions WHERE record_id=:rid
        AND patient_id=:pid ORDER BY number DESC LIMIT 1""",
        rid=rid,
        pid=pid,
    ).scalar_one()
    if latest != vid or not row.extracted:
        raise Denied(409)
    return pid, current(auth, vid, row.extracted)["pages"]


def infer(messages, schema):
    if not slot.acquire(blocking=False):
        raise OSError("Busy")
    try:
        with Worker() as worker:
            return worker.complete(messages, schema)
    finally:
        slot.release()


@router.post("/ask")
def ask_document(request: Request, rid: UUID, vid: UUID, body: Question):
    try:
        with transaction(request.app.state.engine) as db:
            auth = Auth(db, request.app.state.settings.app_env)
            pid, pages = snapshot(auth, request, rid, vid)
            if body.revisions != [p["revision"] for p in pages]:
                raise Denied(409)
            auth.limit("ask:" + str(pid), 6)
    except Denied as exc:
        raise HTTPException(exc.status) from None
    except SQLAlchemyError, OSError, ValueError:
        raise HTTPException(503) from None
    try:
        result = answer(body.question, pages, infer)
    except OSError, ValueError:
        result = None

    def publish(service):
        if snapshot(service, request, rid, vid) != (pid, pages):
            raise Denied(409)
        if result is None:
            raise Denied(503)
        receipt = uuid4()
        service.query(
            """INSERT INTO medivault.answer_receipts(id,patient,version_id,status)
            VALUES (:receipt,:pid,:vid,:status)""",
            receipt=receipt,
            pid=pid,
            vid=vid,
            status=result["status"],
        )
        return result | {"receipt": receipt}

    return execute(request, publish)


@router.post("/answers/{receipt}/feedback")
def rate_document_answer(request: Request, rid: UUID, vid: UUID, receipt: UUID, body: Rating):
    def save(auth):
        pid, _ = snapshot(auth, request, rid, vid)
        if not auth.query(
            """SELECT id FROM medivault.answer_receipts WHERE id=:receipt
            AND patient=:pid AND version_id=:vid""",
            receipt=receipt,
            pid=pid,
            vid=vid,
        ).first():
            raise Denied(404)
        saved = auth.query(
            """INSERT INTO medivault.answer_feedback(receipt,helpful)
            VALUES (:receipt,:helpful) ON CONFLICT DO NOTHING""",
            receipt=receipt,
            helpful=body.helpful,
        )
        if not saved.rowcount:
            raise Denied(409)
        return {"saved": True}

    return execute(request, save)
