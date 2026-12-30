from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field, SecretStr, field_validator
from sqlalchemy.exc import SQLAlchemyError

from app.core.exceptions import error_response
from app.database import transaction
from app.modules.auth import ACCESS_SECONDS, FAMILY_SECONDS, Auth, Denied

ACCESS = "__Host-mv-access"
REFRESH = "__Host-mv-refresh"


class Body(BaseModel):
    model_config = ConfigDict(extra="forbid", str_max_length=254)


class Handle(Body):
    login: str = Field(max_length=254, pattern=r"^[a-z0-9][a-z0-9._+-]*@[a-z0-9.-]+\.invalid$")

    @field_validator("login", mode="before")
    @classmethod
    def normalize(cls, value):
        return value.strip().lower() if isinstance(value, str) else value


class Credentials(Handle):
    password: SecretStr = Field(min_length=15, max_length=128)


class Proof(Body):
    challenge_id: UUID
    code: str = Field(pattern=r"^[0-9]{6}$", repr=False)


class Recovery(Proof):
    new_password: SecretStr = Field(min_length=15, max_length=128)


def guard(request: Request):
    settings = request.app.state.settings
    if settings.app_env == "production" or request.app.state.engine is None:
        raise HTTPException(503)
    if request.method != "GET" and (
        request.headers.get("origin") != settings.frontend_origin
        or request.headers.get("x-medivault-csrf") != "1"
    ):
        raise HTTPException(403)


router = APIRouter(prefix="/auth", tags=["Authentication"], dependencies=[Depends(guard)])


def execute(request, action, *, revocation=False):
    try:
        with transaction(request.app.state.engine) as db:
            service = Auth(db, request.app.state.settings.app_env)
            try:
                if request.method != "GET":
                    # Reserve capacity for withdrawal on shared clinic networks.
                    bucket = "withdraw:" if revocation else "ip:"
                    service.limit(bucket + request.client.host, 60)
                result = action(service)
                status = request.scope["route"].status_code or 200
            except Denied as exc:
                # Do not roll back a failed attempt counter or replay revocation.
                result = error_response(request, exc.status)
                status = exc.status
            service.query(
                """INSERT INTO medivault.auth_events(request_id,operation,outcome)
                   VALUES (:rid,:operation,:outcome)""",
                rid=UUID(request.state.request_id),
                operation=request.scope["route"].name,
                outcome=status,
            )
            return result
    except SQLAlchemyError, OSError:
        return error_response(request, 503)


def cookies(response, pair):
    access, refresh = pair
    for name, value, age in (
        (ACCESS, access, ACCESS_SECONDS),
        (REFRESH, refresh, FAMILY_SECONDS),
    ):
        response.set_cookie(
            name, value, max_age=age, secure=True, httponly=True, samesite="strict"
        )
    return {"authenticated": True}


@router.post("/register", status_code=202)
def register(request: Request, body: Credentials):
    return execute(
        request, lambda auth: auth.start(body.login, body.password.get_secret_value())
    )


@router.post("/otp/verify")
def verify(request: Request, body: Proof):
    def confirm(auth):
        auth.confirm(body.challenge_id, body.code)
        return {"verified": True}

    return execute(request, confirm)


@router.post("/login")
def login(request: Request, response: Response, body: Credentials):
    return execute(
        request,
        lambda auth: cookies(
            response, auth.login(body.login, body.password.get_secret_value())
        ),
    )


@router.get("/session")
def session(request: Request):
    return execute(request, lambda auth: auth.identity(request.cookies.get(ACCESS, "")))


@router.post("/refresh")
def refresh(request: Request, response: Response):
    return execute(
        request, lambda auth: cookies(response, auth.rotate(request.cookies.get(REFRESH, "")))
    )


@router.post("/logout", status_code=204)
def logout(request: Request):
    def revoke(auth):
        auth.rotate(request.cookies.get(REFRESH, ""), logout=True)
        result = Response(status_code=204)
        for name in (ACCESS, REFRESH, "__Host-mv-staff"):
            result.delete_cookie(name, secure=True, httponly=True, samesite="strict")
        return result

    return execute(request, revoke)


@router.post("/password-reset", status_code=202)
def reset(request: Request, body: Handle):
    return execute(request, lambda auth: auth.start(body.login))


@router.post("/password-reset/confirm", status_code=204)
def reset_confirm(request: Request, body: Recovery):
    def confirm(auth):
        auth.confirm(body.challenge_id, body.code, body.new_password.get_secret_value())
        return Response(status_code=204)

    return execute(request, confirm)
