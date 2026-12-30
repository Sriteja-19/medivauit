"""Patient and verified organization administrator mock billing."""

from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Request
from pydantic import Field

from app.api.v1.endpoints.auth import Body, execute, guard
from app.api.v1.endpoints.patients import owner
from app.api.v1.endpoints.records import AuditedRoute
from app.modules import staff, subscriptions

router = APIRouter(
    prefix="/subscriptions",
    tags=["Mock billing"],
    dependencies=[Depends(guard)],
    route_class=AuditedRoute,
)


class Action(Body):
    action: Literal["trial", "checkout", "cancel", "refund"]
    revision: int = Field(strict=True, ge=0)
    amount: int = Field(strict=True, ge=0, le=100000)
    days: int = Field(strict=True, ge=0, le=365)


def handle(request, hospital=None, body=None, key=None):
    def run(auth):
        if hospital:
            member = staff.privileged(auth, request, hospital, "Admin")
            patient = None
            code = member.kind
        else:
            patient = owner(auth, request)["patient_id"]
            code = "Plus"
        if body is None:
            return subscriptions.summary(auth, patient, hospital, code)
        actor = staff.identity(auth, request).actor
        return subscriptions.change(auth, actor, patient, hospital, code, key, body)

    return execute(request, run)


@router.get("/me")
def personal_billing(request: Request):
    return handle(request)


@router.post("/me")
def change_personal_plan(
    request: Request, body: Action, idempotency_key: Annotated[UUID, Header()]
):
    return handle(request, body=body, key=idempotency_key)


@router.get("/organizations/{hospital}")
def organization_billing(request: Request, hospital: UUID):
    return handle(request, hospital)


@router.post("/organizations/{hospital}")
def change_organization_plan(
    request: Request, hospital: UUID, body: Action, idempotency_key: Annotated[UUID, Header()]
):
    return handle(request, hospital, body, idempotency_key)
