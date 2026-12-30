"""Synthetic request queue. No clinical data, arbitrary messages or HTTP enrollment."""

from typing import Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Request
from pydantic import Field

from app.api.v1.endpoints.auth import Body, execute, guard
from app.api.v1.endpoints.patients import owner
from app.api.v1.endpoints.records import AuditedRoute
from app.modules import staff
from app.modules.auth import Denied, digest

router = APIRouter(
    tags=["Service requests"], dependencies=[Depends(guard)], route_class=AuditedRoute
)
CASES = """SELECT c.id,c.kind,c.created,coalesce(s.status,'open') AS status,
    coalesce(s.revision,0) AS revision FROM medivault.service_cases c
    LEFT JOIN LATERAL (SELECT status,revision FROM medivault.case_steps
        WHERE ticket=c.id ORDER BY revision DESC LIMIT 1) s ON true """


class NewCase(Body):
    kind: Literal["support", "export", "erasure", "security"]


class Step(Body):
    revision: int = Field(strict=True, ge=0, le=2)
    status: Literal["reviewing", "closed", "referred", "contained"]


def operator(auth, request):
    settings = request.app.state.settings
    user = staff.identity(auth, request)
    if not settings.operator_member or not settings.operator_factor:
        raise Denied(403)
    hospital = auth.query(
        """SELECT hospital FROM medivault.staff
        WHERE id=:member AND actor=:actor""",
        member=settings.operator_member,
        actor=user.actor,
    ).scalar()
    if not hospital:
        raise Denied(403)
    member = staff.privileged(auth, request, hospital, "Admin")
    if member.id != settings.operator_member or member.factor != settings.operator_factor:
        raise Denied(403)
    return member.id, user.actor


def audit(auth, request, member, action, ticket=None):
    auth.query(
        """INSERT INTO medivault.operator_actions(request_id,member,action,ticket)
        VALUES (:rid,:member,:action,:ticket)""",
        rid=UUID(request.state.request_id),
        member=member,
        action=action,
        ticket=ticket,
    )


def options(row):
    if row["status"] == "open":
        return ["reviewing"]
    if row["status"] == "contained":
        return ["closed"]
    if row["status"] != "reviewing":
        return []
    return [{"security": "contained", "support": "closed"}.get(row["kind"], "referred")]


def append(auth, ticket, revision, status, member=None):
    if not auth.query(
        """INSERT INTO medivault.case_steps(ticket,revision,status,operator_id)
        VALUES (:ticket,:revision,:status,:member) ON CONFLICT DO NOTHING""",
        ticket=ticket,
        revision=revision + 1,
        status=status,
        member=member,
    ).rowcount:
        raise Denied(409)


@router.get("/patients/me/requests")
def personal_cases(request: Request):
    def read(auth):
        pid = owner(auth, request)["patient_id"]
        rows = auth.query(CASES + "WHERE c.patient=:pid ORDER BY c.created DESC", pid=pid)
        return {"patient_id": pid, "items": [dict(r) for r in rows.mappings()]}

    return execute(request, read)


@router.post("/patients/me/requests", status_code=201)
def open_service_case(request: Request, body: NewCase):
    def save(auth):
        pid = owner(auth, request)["patient_id"]
        if auth.query(
            CASES
            + """WHERE c.patient=:pid AND c.kind=:kind
           AND coalesce(s.status,'open') IN ('open','reviewing','contained')""",
            pid=pid,
            kind=body.kind,
        ).first():
            raise Denied(409)
        key = uuid4()
        auth.query(
            """INSERT INTO medivault.service_cases(id,patient,kind)
            VALUES (:key,:pid,:kind)""",
            key=key,
            pid=pid,
            kind=body.kind,
        )
        return {"id": key}

    return execute(request, save)


@router.post("/patients/me/requests/{ticket}/withdraw")
def withdraw_service_case(request: Request, ticket: UUID):
    def save(auth):
        pid = owner(auth, request)["patient_id"]
        row = auth.query(
            CASES + "WHERE c.id=:ticket AND c.patient=:pid", ticket=ticket, pid=pid
        ).first()
        if not row:
            raise Denied(404)
        if row.status not in ("open", "reviewing"):
            raise Denied(409)
        append(auth, ticket, row.revision, "withdrawn")
        return {"saved": True}

    return execute(request, save)


def metrics(auth):
    totals = {"successful": 0, "denied": 0, "failed": 0}
    for row in auth.query("SELECT bucket,total FROM medivault.recent_outcomes"):
        totals[row.bucket] = row.total
    return {"hours": 24, "outcomes": totals}


@router.get("/admin/events")
def operations_dashboard(request: Request):
    def read(auth):
        member, actor = operator(auth, request)
        cases = auth.query(
            CASES
            + """JOIN medivault.patients p ON p.id=c.patient
            WHERE p.user_id<>:actor AND coalesce(s.status,'open')
            IN ('open','reviewing','contained') ORDER BY c.created LIMIT 50""",
            actor=actor,
        )
        queue = [dict(r) | {"actions": options(r)} for r in cases.mappings()]
        pending = auth.query(
            """SELECT m.id,m.role,h.kind FROM medivault.staff m
            JOIN medivault.hospitals h ON h.id=m.hospital
            JOIN medivault.credentials c ON c.user_id=m.actor
            JOIN medivault.staff_keys k ON k.actor=m.actor AND k.generation=c.generation
            LEFT JOIN medivault.staff_reviews r ON r.member=m.id AND r.factor=k.id
            WHERE m.status='active' AND m.actor<>:actor AND r.id IS NULL
            ORDER BY h.created_at,m.id LIMIT 50""",
            actor=actor,
        )
        expiry = auth.query(
            "SELECT expires FROM medivault.staff_sessions WHERE digest=:token",
            token=digest(request.cookies.get(staff.COOKIE, "")),
        ).scalar_one()
        result = metrics(auth) | {
            "expires": expiry,
            "cases": queue,
            "pending": [dict(r) for r in pending.mappings()],
        }
        audit(auth, request, member, "dashboard")
        return result

    return execute(request, read)


@router.post("/admin/export")
def export_outcomes(request: Request):
    def export(auth):
        member, _ = operator(auth, request)
        result = metrics(auth)
        audit(auth, request, member, "export")
        return result

    return execute(request, export)


@router.post("/admin/cases/{ticket}")
def transition_case(request: Request, ticket: UUID, body: Step):
    def save(auth):
        member, actor = operator(auth, request)
        row = (
            auth.query(
                CASES
                + """JOIN medivault.patients p ON p.id=c.patient
            WHERE c.id=:ticket AND p.user_id<>:actor""",
                ticket=ticket,
                actor=actor,
            )
            .mappings()
            .first()
        )
        if not row:
            raise Denied(404)
        if row["revision"] != body.revision or body.status not in options(row):
            raise Denied(409)
        append(auth, ticket, body.revision, body.status, member)
        if body.status == "contained":
            auth.query(
                """UPDATE medivault.user_sessions SET revoked=true
                WHERE user_id=(SELECT p.user_id FROM medivault.patients p
                JOIN medivault.service_cases c ON c.patient=p.id WHERE c.id=:ticket)""",
                ticket=ticket,
            )
        audit(auth, request, member, "transition", ticket)
        return {"saved": True}

    return execute(request, save)
