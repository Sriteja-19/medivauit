"""Synthetic onboarding. Matching never authorizes clinical access."""

from typing import Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Request, Response
from pydantic import Field

from app.api.v1.endpoints.auth import Body, Handle, execute, guard
from app.api.v1.endpoints.records import AuditedRoute
from app.modules import staff
from app.modules.auth import Denied

router = APIRouter(
    prefix="/hospitals",
    tags=["Organizations"],
    dependencies=[Depends(guard)],
    route_class=AuditedRoute,
)


class Application(Body):
    name: str = Field(min_length=2, max_length=100, pattern=r"^[A-Za-z0-9][A-Za-z0-9 .&()-]*$")
    kind: Literal["Hospital", "Clinic"]


class Proof(Body):
    id: UUID
    credential: dict


class Invite(Handle):
    role: Literal["Doctor", "Receptionist", "Nurse"]


class Lookup(Body):
    patient_id: UUID


class Decision(Body):
    confirm: bool = Field(strict=True)


class Draft(Body):
    match_id: UUID
    category: Literal[
        "Lab report", "Prescription", "Radiology", "Discharge summary", "Bill", "Insurance"
    ]


def rows(result):
    return [dict(row) for row in result.mappings()]


@router.get("")
def organizations(request: Request):
    def load(auth):
        user = staff.identity(auth, request)
        memberships = auth.query(
            staff.MEMBERS
            + """
           WHERE m.actor=:actor AND (m.status='active' OR
            (m.status='invited' AND m.expires>:now)) ORDER BY h.created_at""",
            actor=user.actor,
            now=auth.now,
        )
        requests = auth.query(
            """SELECT x.id,h.name,m.role FROM medivault.staff_matches x
           JOIN medivault.hospitals h ON h.id=x.hospital
           JOIN medivault.staff m ON m.id=x.member
           JOIN medivault.patients p ON p.id=x.patient
           WHERE p.user_id=:actor AND x.expires>:now AND x.decision IS NULL
           AND m.status='active'""",
            actor=user.actor,
            now=auth.now,
        )
        items = rows(memberships)
        settings = request.app.state.settings
        for item in items:
            item["operator"] = bool(
                settings.operator_factor
                and item["id"] == settings.operator_member
                and item["factor"] == settings.operator_factor
                and item["role"] == "Admin"
                and item["approved"]
            )
        return {"memberships": items, "requests": rows(requests)}

    return execute(request, load)


@router.post("", status_code=201)
def apply_hospital(body: Application, request: Request):
    def apply(auth):
        user = staff.identity(auth, request)
        auth.limit("applications:" + str(user.actor), 3)
        hid = uuid4()
        auth.query(
            """INSERT INTO medivault.hospitals(id,name,kind,applicant)
            VALUES (:hid,:name,:kind,:actor)""",
            hid=hid,
            name=body.name.strip(),
            kind=body.kind,
            actor=user.actor,
        )
        auth.query(
            """INSERT INTO medivault.staff(id,hospital,actor,role,status,expires)
            VALUES (:id,:hid,:actor,'Admin','active',0)""",
            id=uuid4(),
            hid=hid,
            actor=user.actor,
        )
        return {"id": hid, "state": "pending"}

    return execute(request, apply)


@router.post("/{hospital}/passkey")
def begin_passkey(hospital: UUID, request: Request):
    return execute(request, lambda auth: staff.begin(auth, request, hospital))


@router.post("/{hospital}/verify")
def verify_passkey(hospital: UUID, body: Proof, request: Request, response: Response):
    return execute(request, lambda auth: staff.finish(auth, request, hospital, body, response))


@router.post("/{hospital}/invitations", status_code=202)
def invite_staff(hospital: UUID, body: Invite, request: Request):
    def invite(auth):
        staff.privileged(auth, request, hospital, "Admin")
        auth.query(
            """INSERT INTO medivault.staff(id,hospital,actor,role,status,expires)
           SELECT :id,:hid,u.id,:role,'invited',:expires FROM medivault.users u
           JOIN medivault.credentials c ON c.user_id=u.id WHERE u.login=:login
           ON CONFLICT DO NOTHING""",
            id=uuid4(),
            hid=hospital,
            role=body.role,
            expires=auth.now + 86400,
            login=body.login,
        )
        return {"state": "submitted"}

    return execute(request, invite)


@router.post("/{hospital}/accept")
def accept_invitation(hospital: UUID, request: Request):
    def accept(auth):
        user = staff.identity(auth, request)
        row = auth.query(
            f"""UPDATE medivault.staff m SET status='active'
            WHERE hospital=:hid AND actor=:actor AND status='invited'
            AND expires>:now AND {staff.VERIFIED} RETURNING id""",
            hid=hospital,
            actor=user.actor,
            now=auth.now,
        ).first()
        if not row:
            raise Denied(404)
        return {"state": "accepted"}

    return execute(request, accept)


@router.get("/{hospital}/team")
def team(hospital: UUID, request: Request):
    def load(auth):
        staff.privileged(auth, request, hospital, "Admin")
        return {
            "items": rows(
                auth.query(
                    """SELECT m.id,u.login,m.role,
            CASE WHEN m.status='invited' AND m.expires<=:now THEN 'expired'
            WHEN m.status='active' AND r.approved IS NOT TRUE THEN 'unverified'
            ELSE m.status END AS status
            FROM medivault.staff m JOIN medivault.users u ON u.id=m.actor
            JOIN medivault.credentials c ON c.user_id=m.actor
            LEFT JOIN medivault.staff_keys k ON k.actor=m.actor AND k.generation=c.generation
            LEFT JOIN medivault.staff_reviews r ON r.member=m.id AND r.factor=k.id
            WHERE m.hospital=:hid AND m.role!='Admin' ORDER BY u.login""",
                    hid=hospital,
                    now=auth.now,
                )
            )
        }

    return execute(request, load)


@router.post("/{hospital}/deactivate/{member}")
def deactivate(hospital: UUID, member: UUID, request: Request):
    def remove(auth):
        staff.privileged(auth, request, hospital, "Admin")
        if not auth.query(
            """UPDATE medivault.staff SET status='inactive'
            WHERE id=:mid AND hospital=:hid AND role!='Admin' AND status!='inactive'
            RETURNING id""",
            mid=member,
            hid=hospital,
        ).first():
            raise Denied(404)
        return {"state": "inactive"}

    return execute(request, remove)


@router.post("/{hospital}/lookup")
def lookup(hospital: UUID, body: Lookup, request: Request):
    def match(auth):
        m = staff.privileged(auth, request, hospital, "Receptionist", "Doctor")
        auth.limit("lookup:" + str(m.id), 5)
        mid = uuid4()
        auth.query(
            """INSERT INTO medivault.staff_matches(id,hospital,member,patient,expires)
            VALUES (:id,:hid,:member,(SELECT id FROM medivault.patients WHERE id=:pid),
            :expires)""",
            id=mid,
            hid=hospital,
            member=m.id,
            pid=body.patient_id,
            expires=auth.now + 600,
        )
        return {"id": mid, "state": "pending"}

    return execute(request, match)


@router.post("/matches/{match_id}/decision")
def decide_match(match_id: UUID, body: Decision, request: Request):
    def decide(auth):
        user = staff.identity(auth, request)
        if not auth.query(
            """UPDATE medivault.staff_matches x SET decision=:decision
            FROM medivault.patients p,medivault.staff m
            WHERE x.id=:id AND x.patient=p.id AND p.user_id=:actor
            AND x.expires>:now AND x.decision IS NULL AND x.member=m.id AND m.status='active'
            RETURNING x.id""",
            decision=body.confirm,
            id=match_id,
            actor=user.actor,
            now=auth.now,
        ).first():
            raise Denied(404)
        return {"state": "recorded"}

    return execute(request, decide)


@router.get("/{hospital}/matches")
def matches(hospital: UUID, request: Request):
    def load(auth):
        m = staff.privileged(auth, request, hospital, "Receptionist", "Doctor")
        return {
            "items": rows(
                auth.query(
                    """SELECT x.id,x.decision IS TRUE AS confirmed,
            d.category FROM medivault.staff_matches x
            LEFT JOIN medivault.encounter_drafts d ON d.match_id=x.id
            WHERE x.member=:mid AND x.hospital=:hid AND x.expires>:now
            ORDER BY x.expires DESC""",
                    mid=m.id,
                    hid=hospital,
                    now=auth.now,
                )
            )
        }

    return execute(request, load)


@router.post("/{hospital}/drafts", status_code=201)
def prepare_encounter(hospital: UUID, body: Draft, request: Request):
    def prepare(auth):
        m = staff.privileged(auth, request, hospital, "Doctor")
        if not auth.query(
            """INSERT INTO medivault.encounter_drafts(id,match_id,member,category)
            SELECT :id,x.id,:mid,:category FROM medivault.staff_matches x
            WHERE x.id=:match AND x.hospital=:hid AND x.member=:mid
            AND x.decision IS TRUE AND x.expires>:now
            ON CONFLICT DO NOTHING RETURNING id""",
            id=uuid4(),
            mid=m.id,
            category=body.category,
            match=body.match_id,
            hid=hospital,
            now=auth.now,
        ).first():
            raise Denied(404)
        return {"state": "awaiting_consent"}

    return execute(request, prepare)
