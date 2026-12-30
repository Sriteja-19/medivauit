"""Local emergency drills. No public or production access."""

from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from pydantic import Field

from app.api.v1.endpoints.auth import Body, execute, guard
from app.api.v1.endpoints.records import AuditedRoute
from app.modules import emergency

router = APIRouter(
    prefix="/emergency",
    tags=["Synthetic drills"],
    dependencies=[Depends(guard)],
    route_class=AuditedRoute,
)


class Scope(Body):
    hospital: UUID


class Drill(Scope):
    scenario: Literal[
        "arrival",
        "private",
        "duplicate_phone",
        "consent",
        "refusal",
        "revoked",
        "unknown",
        "disabled",
        "audit_outage",
        "clock_outage",
    ]
    reason: Literal["unresponsive", "routine", "unspecified"]
    proof: str = Field(max_length=16)
    attempt: UUID


class Review(Scope):
    outcome: Literal["accepted", "escalated"]


@router.post("/requests", status_code=201)
def start_drill(body: Drill, request: Request):
    return execute(request, lambda auth: emergency.start(auth, request, body))


@router.post("/requests/{rid}/read")
def read_drill(rid: UUID, body: Scope, request: Request):
    return execute(request, lambda auth: emergency.read(auth, request, body.hospital, rid))


@router.get("/history/{hospital}")
def drill_history(hospital: UUID, request: Request):
    return execute(request, lambda auth: emergency.history(auth, request, hospital))


@router.post("/requests/{rid}/reviews", status_code=201)
def review_drill(rid: UUID, body: Review, request: Request):
    return execute(request, lambda auth: emergency.review(auth, request, body, rid))
