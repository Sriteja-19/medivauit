"""Owner-only access to synthetic document versions."""

from datetime import date
from pathlib import Path
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.routing import APIRoute
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy.exc import SQLAlchemyError
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import UploadFile
from starlette.formparsers import MultiPartException, MultiPartParser

from app.api.v1.endpoints.auth import execute, guard
from app.api.v1.endpoints.patients import owner
from app.database import transaction
from app.modules import storage, vault
from app.modules.auth import Auth, Denied


class AuditedRoute(APIRoute):
    """Use the existing outcome log even for denials before the service runs."""

    def get_route_handler(self):
        handler = super().get_route_handler()

        async def audited(request):
            try:
                return await handler(request)
            except RequestValidationError:
                status = 422
            except HTTPException as exc:
                if exc.status_code >= 500:
                    raise
                status = exc.status_code

            def deny(service):
                raise Denied(status)

            return await run_in_threadpool(execute, request, deny)

        return audited


router = APIRouter(
    prefix="/records", tags=["Vault"], dependencies=[Depends(guard)], route_class=AuditedRoute
)
MAX_BODY = storage.LIMIT + 16384


class Metadata(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    title: str = Field(min_length=1, max_length=100)
    category: Literal[
        "Lab report", "Prescription", "Radiology", "Discharge summary", "Bill", "Insurance"
    ]
    occurred_on: date
    record_id: UUID | None = None


class BoundedMultipart(MultiPartParser):
    spool_max_size = MAX_BODY + 1


def preflight(request, authorize=owner):
    try:
        with transaction(request.app.state.engine) as db:
            try:
                authorize(Auth(db, request.app.state.settings.app_env), request)
                return
            except Denied as denial:
                # Commit any scoped denial event before the route logs the HTTP outcome.
                status = denial.status
        raise HTTPException(status)
    except SQLAlchemyError:
        raise HTTPException(503) from None


async def bounded(request):
    total = 0
    async for chunk in request.stream():
        total += len(chunk)
        if total > MAX_BODY:
            raise HTTPException(413)
        yield chunk


@router.post("", status_code=202)
async def upload(request: Request, tasks: BackgroundTasks):
    await run_in_threadpool(preflight, request)
    key, meta, data, mime = await parse_upload(request)

    def schedule(pid, rid, vid):
        tasks.add_task(vault.process, request.app.state.engine, pid, rid, vid)

    return await run_in_threadpool(
        execute,
        request,
        lambda service: vault.add(
            service, owner(service, request), key, meta, data, mime, schedule
        ),
    )


async def parse_upload(request: Request):
    if not request.headers.get("content-type", "").lower().startswith("multipart/form-data;"):
        raise HTTPException(415)
    try:
        key = UUID(request.headers.get("idempotency-key", ""))
        if int(request.headers.get("content-length", "0")) > MAX_BODY:
            raise HTTPException(413)
        form = await BoundedMultipart(
            request.headers, bounded(request), max_files=1, max_fields=4, max_part_size=1024
        ).parse()
        try:
            file = form.get("file")
            if not isinstance(file, UploadFile) or len(form.multi_items()) != len(form):
                raise HTTPException(422)
            meta = Metadata.model_validate({k: v for k, v in form.items() if k != "file"})
            if meta.occurred_on > date.today():
                raise HTTPException(422)
            mime = file.content_type
            if Path(file.filename or "").suffix.lower() not in storage.TYPES.get(mime, ()):
                raise HTTPException(415)
            data = await file.read(storage.LIMIT + 1)
        finally:
            await form.close()
    except MultiPartException, ValueError, ValidationError:
        raise HTTPException(422) from None
    if len(data) > storage.LIMIT:
        raise HTTPException(413)
    if not data:
        raise HTTPException(422)

    return key, meta, data, mime


@router.get("")
def list_records(request: Request):
    def read(service):
        pid = owner(service, request)["patient_id"]
        items = service.query(
            """SELECT r.id,r.title,r.category,r.occurred_on,
                v.state,v.number FROM medivault.records r JOIN LATERAL (
                SELECT state,number FROM medivault.record_versions
                WHERE record_id=r.id ORDER BY number DESC LIMIT 1) v ON true
                WHERE r.patient_id=:pid AND r.deleted_at IS NULL
                ORDER BY r.occurred_on DESC,r.id""",
            pid=pid,
        ).mappings()
        return {"items": [dict(row) for row in items], "next_cursor": None}

    return execute(request, read)


@router.get("/activity")
def vault_activity(request: Request):
    def read(service):
        pid = owner(service, request)["patient_id"]
        rows = service.query(
            """SELECT e.id,e.action,e.created_at,r.title,v.number
            FROM medivault.record_events e JOIN medivault.records r ON e.record_id=r.id
            LEFT JOIN medivault.record_versions v ON e.version_id=v.id
            WHERE e.patient_id=:pid ORDER BY e.created_at DESC,e.id LIMIT 50""",
            pid=pid,
        ).mappings()
        return {"items": [dict(r) for r in rows]}

    return execute(request, read)


@router.get("/{record_id}")
def record_detail(request: Request, record_id: UUID):
    return execute(
        request,
        lambda service: vault.details(
            service, owner(service, request)["patient_id"], record_id
        ),
    )


@router.get("/{record_id}/versions/{version_id}/content")
def record_content(request: Request, record_id: UUID, version_id: UUID):
    def content(service):
        mime, n, data = vault.download(
            service, owner(service, request)["patient_id"], record_id, version_id
        )
        return attachment(mime, n, data)

    return execute(request, content)


def attachment(mime, n, data):
    name = f"document-v{n}" + storage.TYPES[mime][0]
    return Response(
        data,
        media_type=mime,
        headers={
            "Content-Disposition": f'attachment; filename="{name}"',
            "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": "sandbox",
        },
    )


@router.post("/{record_id}/versions/{version_id}/retry", status_code=202)
def retry_scan(request: Request, record_id: UUID, version_id: UUID, tasks: BackgroundTasks):
    def retry(service):
        pid = owner(service, request)["patient_id"]
        vault.record(service, pid, record_id)
        changed = service.query(
            """UPDATE medivault.record_versions SET state='pending'
            WHERE patient_id=:pid AND record_id=:rid AND id=:vid
            AND state IN ('pending','blocked') RETURNING id""",
            pid=pid,
            rid=record_id,
            vid=version_id,
        ).first()
        if not changed:
            raise Denied(404)
        vault.event(service, pid, record_id, version_id, "scan requested")
        tasks.add_task(vault.process, request.app.state.engine, pid, record_id, version_id)
        return {"job_id": version_id, "state": "pending"}

    return execute(request, retry)


@router.delete("/{record_id}", status_code=202)
def request_deletion(request: Request, record_id: UUID):
    def remove(service):
        pid = owner(service, request)["patient_id"]
        result = service.query(
            """UPDATE medivault.records SET deleted_at=clock_timestamp()
            WHERE patient_id=:pid AND id=:rid AND deleted_at IS NULL RETURNING id""",
            pid=pid,
            rid=record_id,
        ).first()
        if not result:
            raise Denied(404)
        vault.event(service, pid, record_id, None, "deletion requested")
        return {"state": "deletion_requested"}

    return execute(request, remove)
