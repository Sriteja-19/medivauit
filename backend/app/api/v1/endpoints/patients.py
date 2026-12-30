"""Private self-service routes. Only the verified session selects the owner."""

from datetime import date
from typing import Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, ConfigDict, Field, StrictBool, field_validator, model_validator

from app.api.v1.endpoints.auth import ACCESS, Handle, execute, guard
from app.modules.auth import Denied

router = APIRouter(prefix="/patients/me", tags=["Patient"], dependencies=[Depends(guard)])


class Update(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    display_name: str = Field(default="", max_length=80)
    city: str = Field(default="", max_length=80)
    birth_date: date | None = None
    mask_id: StrictBool = True
    date_style: Literal["long", "short"] = "long"

    @field_validator("birth_date", mode="before")
    @classmethod
    def valid_date(cls, value):
        if value is None:
            return None
        if (
            not isinstance(value, str)
            or len(value) != 10
            or date.fromisoformat(value) > date.today()
        ):
            raise ValueError("Use an existing date")
        return value

    @model_validator(mode="after")
    def present(self):
        if not self.model_fields_set:
            raise ValueError("No fields supplied")
        return self


class Contact(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    name: str = Field(min_length=1, max_length=80)
    relationship: str = Field(min_length=1, max_length=40)
    email: str

    @field_validator("email")
    @classmethod
    def synthetic(cls, value):
        return Handle(login=value).login


def owner(service, request):
    uid = service.identity(request.cookies.get(ACCESS, ""))["user_id"]
    write = request.method != "GET"
    profile = (
        service.query(
            """
        SELECT f.patient_id,f.display_name,f.birth_date,f.city,f.mask_id,f.date_style,f.version
        FROM medivault.patients p JOIN medivault.patient_profiles f ON f.patient_id=p.id
        WHERE p.user_id=:uid
    """
            + (" FOR UPDATE OF f" if write else ""),
            uid=uid,
        )
        .mappings()
        .first()
    )
    if not profile:
        raise Denied(403)
    if write and request.headers.get("if-match") != f'"{profile["version"]}"':
        raise Denied(412)
    return dict(profile)


def summary(service, profile):
    profile["contacts"] = [
        dict(row)
        for row in service.query(
            """
        SELECT id,name,relationship,email FROM medivault.emergency_contacts
        WHERE patient_id=:pid AND NOT archived ORDER BY name,id
    """,
            pid=profile["patient_id"],
        ).mappings()
    ]
    return profile


@router.get("")
def patient_summary(request: Request):
    return execute(request, lambda service: summary(service, owner(service, request)))


def save(service, profile, values):
    # Only the explicit profile allowlist below may become SQL identifiers.
    fields = ["display_name", "city", "birth_date", "mask_id", "date_style"]
    setters = [name + "=:" + name for name in fields if name in values]
    setters.append("version=gen_random_uuid()")
    updated = (
        service.query(
            "UPDATE medivault.patient_profiles SET "
            + ", ".join(setters)
            + " WHERE patient_id=:pid RETURNING patient_id,display_name,city,birth_date,"
            "mask_id,date_style,version",
            pid=profile["patient_id"],
            **values,
        )
        .mappings()
        .one()
    )
    return summary(service, dict(updated))


@router.patch("")
def update_profile(request: Request, body: Update):
    return execute(
        request,
        lambda service: save(
            service, owner(service, request), body.model_dump(exclude_unset=True)
        ),
    )


def change(request, body=None, contact_id=None):
    def apply(service):
        profile = owner(service, request)
        pid = profile["patient_id"]
        existing = summary(service, profile)["contacts"]
        if contact_id and not any(row["id"] == contact_id for row in existing):
            raise Denied(404)
        if body and any(
            row["email"] == body.email and row["id"] != contact_id for row in existing
        ):
            raise Denied(409)
        if not contact_id:
            if len(existing) >= 5:
                raise Denied(409)
            service.query(
                """INSERT INTO medivault.emergency_contacts
                (id,patient_id,name,relationship,email)
                VALUES (:id,:pid,:name,:relationship,:email)""",
                id=uuid4(),
                pid=pid,
                **body.model_dump(),
            )
        else:
            fields = (
                "name=:name,relationship=:relationship,email=:email"
                if body
                else "archived=true"
            )
            service.query(
                "UPDATE medivault.emergency_contacts SET "
                + fields
                + " WHERE id=:id AND patient_id=:pid AND NOT archived",
                id=contact_id,
                pid=pid,
                **(body.model_dump() if body else {}),
            )
        return save(service, profile, {})

    return execute(request, apply)


@router.post("/contacts", status_code=201)
def add_contact(request: Request, body: Contact):
    return change(request, body)


@router.patch("/contacts/{contact_id}")
def edit_contact(request: Request, contact_id: UUID, body: Contact):
    return change(request, body, contact_id)


@router.delete("/contacts/{contact_id}")
def archive_contact(request: Request, contact_id: UUID):
    return change(request, contact_id=contact_id)


@router.get("/timeline")
def patient_timeline(request: Request):
    def read(service):
        profile = owner(service, request)
        rows = service.query(
            """SELECT id,occurred_on,title FROM medivault.timeline_entries
            WHERE patient_id=:pid
            UNION ALL SELECT r.id,r.occurred_on,r.title FROM medivault.records r
            WHERE r.patient_id=:pid AND r.deleted_at IS NULL AND EXISTS (
              SELECT FROM medivault.record_versions v
              WHERE v.record_id=r.id AND v.state='ready')
            ORDER BY occurred_on DESC,id LIMIT 50""",
            pid=profile["patient_id"],
        ).mappings()
        return {"patient_id": profile["patient_id"], "items": [dict(row) for row in rows]}

    return execute(request, read)
