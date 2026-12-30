"""Private synthetic organizer. No delivery, filing or registry integration."""

from datetime import date, datetime, timedelta, timezone
from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Request
from pydantic import Field, StrictBool, field_validator

from app.api.v1.endpoints.auth import Body, execute, guard
from app.api.v1.endpoints.patients import owner
from app.api.v1.endpoints.records import AuditedRoute
from app.modules.auth import Denied
from app.modules.subscriptions import claim_limit

router = APIRouter(
    tags=["Private organizer"], dependencies=[Depends(guard)], route_class=AuditedRoute
)
Reference = Annotated[str, Field(pattern=r"^DEMO-[A-Z0-9-]{1,27}$")]


class Renewal(Body):
    expires: date
    reminders: StrictBool

    @field_validator("expires", mode="before")
    @classmethod
    def calendar_date(cls, value):
        if not isinstance(value, str) or date.fromisoformat(value).isoformat() != value:
            raise ValueError("Expected ISO date")
        return value


class Policy(Renewal):
    insurer: str = Field(min_length=2, max_length=60, pattern=r"^[A-Za-z][A-Za-z .&'-]+$")
    reference: Reference


class Change(Renewal):
    revision: int = Field(strict=True, ge=1)


class Claim(Body):
    reference: Reference
    documents: list[UUID] = Field(min_length=1, max_length=50)


class Stage(Body):
    stage: Literal["preparing", "review", "closed"]
    revision: int = Field(strict=True, ge=1)


class Preference(Body):
    preference: Literal["interested", "decline", "unset"]
    revision: int = Field(strict=True, ge=0)


def today():
    return datetime.now(timezone(timedelta(hours=5, minutes=30))).date()


def notices(policies, day):
    items = []
    for policy in policies:
        remaining = (policy["expires"] - day).days
        unit = "day" if remaining == 1 else "days"
        if policy["reminders"] and 0 <= remaining <= 30:
            items.append(
                {
                    "policy": policy["id"],
                    "days": remaining,
                    "preview": "A saved policy expires today."
                    if remaining == 0
                    else f"A saved policy expires in {remaining} {unit}.",
                }
            )
    return {"mock": True, "as_of": day, "items": items}


def policies(auth, pid):
    return [
        dict(r)
        for r in auth.query(
            """SELECT id,insurer,reference,expires,reminders,revision
        FROM medivault.insurance_policies WHERE patient=:pid ORDER BY expires,id""",
            pid=pid,
        ).mappings()
    ]


def documents(auth, pid):
    return {
        r["id"]: dict(r)
        for r in auth.query(
            """SELECT v.id,v.number,r.title,r.category
        FROM medivault.records r JOIN LATERAL (
        SELECT id,number,state FROM medivault.record_versions
        WHERE patient_id=:pid AND record_id=r.id ORDER BY number DESC LIMIT 1
        ) v ON v.state='ready' WHERE r.patient_id=:pid AND r.deleted_at IS NULL
        ORDER BY r.title,r.id FOR SHARE OF r""",
            pid=pid,
        ).mappings()
    }


def preference(auth, pid):
    row = (
        auth.query(
            """SELECT revision,preference FROM medivault.organ_donation_preferences
        WHERE patient=:pid ORDER BY revision DESC LIMIT 1""",
            pid=pid,
        )
        .mappings()
        .first()
    )
    return dict(row) if row else {"revision": 0, "preference": "unset"}


@router.get("/notifications")
def preview_notices(request: Request):
    return execute(
        request,
        lambda auth: notices(policies(auth, owner(auth, request)["patient_id"]), today()),
    )


@router.get("/insurance/policies")
def organizer(request: Request):
    def read(auth):
        pid = owner(auth, request)["patient_id"]
        rows = policies(auth, pid)
        docs = documents(auth, pid)
        claims = {}
        for row in auth.query(
            """SELECT c.id,c.policy,c.reference,c.stage,c.revision,d.version_id
            FROM medivault.insurance_claims c
            JOIN medivault.insurance_policies p ON p.id=c.policy
            JOIN medivault.insurance_claim_documents d ON d.claim=c.id
            WHERE p.patient=:pid ORDER BY c.reference,c.id,d.version_id""",
            pid=pid,
        ).mappings():
            entry = dict(row)
            vid = entry.pop("version_id")
            claim = claims.setdefault(row["id"], entry | {"documents": []})
            claim["documents"].append(docs.get(vid))
        return {
            "patient_id": pid,
            "claim_limit": claim_limit(auth, pid),
            "policies": rows,
            "claims": list(claims.values()),
            "documents": list(docs.values()),
            "donation": preference(auth, pid),
            "notices": notices(rows, today()),
        }

    return execute(request, read)


@router.post("/insurance/policies", status_code=201)
def add_policy(request: Request, body: Policy):
    def save(auth):
        pid = owner(auth, request)["patient_id"]
        key = uuid4()
        if not auth.query(
            """INSERT INTO medivault.insurance_policies
            (id,patient,insurer,reference,expires,reminders)
            VALUES (:key,:pid,:insurer,:reference,:expires,:reminders)
            ON CONFLICT DO NOTHING""",
            key=key,
            pid=pid,
            **body.model_dump(),
        ).rowcount:
            raise Denied(409)
        return {"id": key}

    return execute(request, save)


@router.patch("/insurance/policies/{policy}")
def renew_policy(request: Request, policy: UUID, body: Change):
    def save(auth):
        pid = owner(auth, request)["patient_id"]
        if not auth.query(
            """UPDATE medivault.insurance_policies
            SET expires=:expires,reminders=:reminders,revision=revision+1
            WHERE id=:policy AND patient=:pid AND revision=:revision""",
            policy=policy,
            pid=pid,
            **body.model_dump(),
        ).rowcount:
            raise Denied(409)
        return {"saved": True}

    return execute(request, save)


@router.post("/insurance/policies/{policy}/claims", status_code=201)
def add_claim(request: Request, policy: UUID, body: Claim):
    def save(auth):
        pid = owner(auth, request)["patient_id"]
        if not auth.query(
            """SELECT id FROM medivault.insurance_policies
            WHERE id=:policy AND patient=:pid""",
            policy=policy,
            pid=pid,
        ).first():
            raise Denied(404)
        if len(body.documents) > claim_limit(auth, pid):
            raise Denied(422)
        if len(set(body.documents)) != len(body.documents):
            raise Denied(422)
        if not set(body.documents).issubset(documents(auth, pid)):
            raise Denied(404)
        key = uuid4()
        if not auth.query(
            """INSERT INTO medivault.insurance_claims(id,policy,reference)
            VALUES (:key,:policy,:reference) ON CONFLICT DO NOTHING""",
            policy=policy,
            key=key,
            reference=body.reference,
        ).rowcount:
            raise Denied(409)
        for vid in body.documents:
            auth.query(
                """INSERT INTO medivault.insurance_claim_documents(claim,version_id)
                VALUES (:key,:vid)""",
                key=key,
                vid=vid,
            )
        return {"id": key}

    return execute(request, save)


@router.patch("/insurance/claims/{claim}")
def update_claim(request: Request, claim: UUID, body: Stage):
    def save(auth):
        pid = owner(auth, request)["patient_id"]
        if not auth.query(
            """UPDATE medivault.insurance_claims
            SET stage=:stage,revision=revision+1 WHERE id=:claim AND revision=:revision
            AND policy IN (SELECT id FROM medivault.insurance_policies WHERE patient=:pid)""",
            claim=claim,
            pid=pid,
            **body.model_dump(),
        ).rowcount:
            raise Denied(409)
        return {"saved": True}

    return execute(request, save)


@router.patch("/donation-preference")
def revise_preference(request: Request, body: Preference):
    def save(auth):
        pid = owner(auth, request)["patient_id"]
        if preference(auth, pid)["revision"] != body.revision:
            raise Denied(409)
        auth.query(
            """INSERT INTO medivault.organ_donation_preferences
            (patient,revision,preference) VALUES (:pid,:revision,:value)""",
            pid=pid,
            revision=body.revision + 1,
            value=body.preference,
        )
        return {"saved": True}

    return execute(request, save)
