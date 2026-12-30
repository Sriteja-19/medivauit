"""Session-bound sharing. No patient or doctor identifier supplied as authority."""

from typing import Literal
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, Request
from pydantic import Field
from starlette.concurrency import run_in_threadpool

from app.api.v1.endpoints.auth import Body, execute, guard
from app.api.v1.endpoints.records import AuditedRoute, attachment, parse_upload, preflight
from app.modules import consent, vault

router = APIRouter(tags=["Consent"], dependencies=[Depends(guard)], route_class=AuditedRoute)
Purpose = Literal["encounter_review", "follow_up"]


class Proposal(Body):
    hospital: UUID
    match_id: UUID
    action: Literal["read", "upload"]
    purpose: Purpose
    minutes: int = Field(strict=True, ge=1, le=1440)


class Decision(Body):
    approve: bool = Field(strict=True)
    version_id: UUID | None = None
    minutes: int | None = Field(default=None, strict=True, ge=1, le=1440)


@router.post("/consents", status_code=201)
def request_consent(request: Request, body: Proposal):
    return execute(request, lambda auth: consent.ask(auth, request, body))


@router.get("/consents")
def patient_consents(request: Request):
    return execute(request, lambda auth: consent.listing(auth, request))


@router.post("/consents/{cid}/decision")
def consent_decision(request: Request, cid: UUID, body: Decision):
    return execute(request, lambda auth: consent.decide(auth, request, cid, body))


@router.post("/consents/{cid}/revoke", status_code=204)
def revoke_consent(request: Request, cid: UUID):
    return execute(request, lambda auth: consent.revoke(auth, request, cid), revocation=True)


@router.get("/patients/me/access-history")
def access_history(request: Request, before: UUID | None = None):
    return execute(request, lambda auth: consent.history(auth, request, before))


@router.get("/consents/doctor/{hospital}")
def doctor_consents(request: Request, hospital: UUID):
    return execute(request, lambda auth: consent.listing(auth, request, hospital))


@router.get("/consents/doctor/{hospital}/{cid}/versions/{vid}")
def shared_version(request: Request, hospital: UUID, cid: UUID, vid: UUID, purpose: Purpose):
    return execute(
        request,
        lambda auth: attachment(*consent.read(auth, request, hospital, cid, purpose, vid)),
    )


@router.post("/consents/doctor/{hospital}/{cid}/upload", status_code=202)
async def encounter_upload(
    request: Request, hospital: UUID, cid: UUID, purpose: Purpose, tasks: BackgroundTasks
):
    def check(auth, req):
        consent.authorize(auth, req, hospital, cid, "upload", purpose)

    await run_in_threadpool(preflight, request, check)
    parsed = await parse_upload(request)

    def schedule(pid, rid, vid):
        tasks.add_task(vault.process, request.app.state.engine, pid, rid, vid)

    return await run_in_threadpool(
        execute,
        request,
        lambda auth: consent.contribute(
            auth, request, hospital, cid, purpose, parsed, schedule
        ),
    )
