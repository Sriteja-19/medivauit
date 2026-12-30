"""Patient-managed family invitations. No external messaging."""

from uuid import UUID

from fastapi import APIRouter, Depends, Request
from pydantic import Field, SecretStr

from app.api.v1.endpoints.auth import Body, Handle, execute, guard
from app.api.v1.endpoints.records import AuditedRoute, attachment
from app.modules import caregivers

router = APIRouter(
    prefix="/caregivers",
    tags=["Family"],
    dependencies=[Depends(guard)],
    route_class=AuditedRoute,
)


class Invitation(Handle):
    minutes: int = Field(strict=True, ge=1, le=1440)
    alerts: bool = Field(strict=True, default=False)
    version_ids: list[UUID] = Field(min_length=1, max_length=10)


class Acceptance(Body):
    password: SecretStr = Field(min_length=15, max_length=128)


class Settings(Body):
    muted: bool = Field(strict=True)


@router.get("")
def family_dashboard(request: Request):
    return execute(request, lambda auth: caregivers.overview(auth, request))


@router.post("/invitations", status_code=202)
def invite_caregiver(request: Request, body: Invitation):
    return execute(request, lambda auth: caregivers.invite(auth, request, body))


@router.post("/{gid}/accept")
def accept_caregiver(request: Request, gid: UUID, body: Acceptance):
    return execute(request, lambda auth: caregivers.respond(auth, request, gid, body.password))


@router.post("/{gid}/decline")
def decline_caregiver(request: Request, gid: UUID):
    return execute(request, lambda auth: caregivers.respond(auth, request, gid))


@router.post("/{gid}/revoke", status_code=204)
def withdraw_caregiver(request: Request, gid: UUID):
    return execute(request, lambda auth: caregivers.revoke(auth, request, gid), revocation=True)


@router.patch("/{gid}/settings")
def caregiver_alerts(request: Request, gid: UUID, body: Settings):
    return execute(request, lambda auth: caregivers.mute(auth, request, gid, body.muted))


@router.get("/{gid}/versions/{vid}")
def caregiver_version(request: Request, gid: UUID, vid: UUID):
    return execute(request, lambda auth: attachment(*caregivers.read(auth, request, gid, vid)))
