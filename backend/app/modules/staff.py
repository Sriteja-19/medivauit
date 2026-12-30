"""Local organization and passkey authorization. Only the operator CLI reviews keys."""

import json
import secrets
from uuid import UUID, uuid4

import webauthn
from webauthn.helpers.structs import (
    AuthenticatorSelectionCriteria,
    PublicKeyCredentialDescriptor,
    UserVerificationRequirement,
)

from app.modules.auth import Denied, digest

COOKIE = "__Host-mv-staff"
UV = UserVerificationRequirement.REQUIRED

# Password resets invalidate the reviewed generation, including the founding admin.
VERIFIED = """EXISTS (
 SELECT 1 FROM medivault.staff a
 JOIN medivault.credentials c ON c.user_id=a.actor
 JOIN medivault.staff_keys k ON k.actor=a.actor AND k.generation=c.generation
 JOIN medivault.staff_reviews r ON r.member=a.id AND r.factor=k.id
 WHERE a.hospital=m.hospital AND a.role='Admin' AND a.status='active' AND r.approved
)"""
MEMBERS = f"""SELECT m.id,m.hospital,m.role,m.status,h.name,h.kind,
 k.id AS factor,r.approved,{VERIFIED} AS verified
 FROM medivault.staff m JOIN medivault.hospitals h ON h.id=m.hospital
 JOIN medivault.credentials c ON c.user_id=m.actor
 LEFT JOIN medivault.staff_keys k ON k.actor=m.actor AND k.generation=c.generation
 LEFT JOIN medivault.staff_reviews r ON r.member=m.id AND r.factor=k.id"""


def identity(auth, request):
    row = auth.query(
        """SELECT s.user_id AS actor,s.id AS family,c.generation
        FROM medivault.session_tokens t JOIN medivault.user_sessions s ON s.id=t.family
        JOIN medivault.credentials c ON c.user_id=s.user_id
        WHERE t.access_digest=:token AND NOT t.spent AND NOT s.revoked
        AND t.expires>:now AND s.expires>:now""",
        token=digest(request.cookies.get("__Host-mv-access", "")),
        now=auth.now,
    ).first()
    if not row:
        raise Denied()
    return row


def membership(auth, user, hospital):
    member = auth.query(
        MEMBERS
        + """
        WHERE m.actor=:actor AND m.hospital=:hospital AND m.status='active'
        FOR UPDATE OF m""",
        actor=user.actor,
        hospital=hospital,
    ).first()
    if not member or (member.role != "Admin" and not member.verified):
        raise Denied(403)
    return member


def privileged(auth, request, hospital, *roles):
    user = identity(auth, request)
    member = membership(auth, user, hospital)
    if not member.verified or not member.approved or member.role not in roles:
        raise Denied(403)
    if not auth.query(
        """SELECT 1 FROM medivault.staff_sessions s
        JOIN medivault.staff_reviews r ON r.id=s.review
        WHERE s.family=:family AND s.digest=:token AND s.expires>:now
        AND r.member=:mid AND r.factor=:factor AND r.approved""",
        family=user.family,
        token=digest(request.cookies.get(COOKIE, "")),
        now=auth.now,
        mid=member.id,
        factor=member.factor,
    ).first():
        raise Denied(403)
    return member


def begin(auth, request, hospital):
    user = identity(auth, request)
    m = membership(auth, user, hospital)
    auth.limit("staff-begin:" + str(user.actor), 6)
    if not m.factor:
        action = "enroll"
        options = webauthn.generate_registration_options(
            rp_id="localhost",
            rp_name="MediVault local",
            user_name=str(user.actor),
            user_id=user.actor.bytes,
            authenticator_selection=AuthenticatorSelectionCriteria(user_verification=UV),
        )
    else:
        if not m.approved or not m.verified:
            raise Denied(403)
        action = "unlock"
        key = auth.query(
            "SELECT credential FROM medivault.staff_keys WHERE id=:id", id=m.factor
        ).scalar_one()
        options = webauthn.generate_authentication_options(
            rp_id="localhost",
            user_verification=UV,
            allow_credentials=[PublicKeyCredentialDescriptor(id=bytes(key))],
        )
    cid = uuid4()
    auth.query(
        """INSERT INTO medivault.staff_challenges
        (id,member,family,challenge,action,expires)
        VALUES (:cid,:mid,:family,:challenge,:action,:expires)""",
        cid=cid,
        mid=m.id,
        family=user.family,
        challenge=options.challenge,
        action=action,
        expires=auth.now + 90,
    )
    return {
        "id": cid,
        "action": action,
        "options": json.loads(webauthn.options_to_json(options)),
    }


def finish(auth, request, hospital, body, response):
    user = identity(auth, request)
    m = membership(auth, user, hospital)
    auth.limit("staff-proof:" + str(user.actor), 6)
    challenge = auth.query(
        """UPDATE medivault.staff_challenges SET used=true
        WHERE id=:cid AND member=:mid AND family=:family AND NOT used AND expires>:now
        RETURNING action,challenge""",
        cid=body.id,
        mid=m.id,
        family=user.family,
        now=auth.now,
    ).first()
    if not challenge:
        raise Denied(403)
    params = dict(
        credential=body.credential,
        expected_challenge=bytes(challenge.challenge),
        expected_origin=request.app.state.settings.frontend_origin,
        expected_rp_id="localhost",
        require_user_verification=True,
    )
    if challenge.action == "enroll":
        if m.factor:
            raise Denied(403)
        try:
            proof = webauthn.verify_registration_response(**params)
        except Exception:
            raise Denied(403) from None
        added = auth.query(
            """INSERT INTO medivault.staff_keys
            (id,actor,generation,credential,public_key,counter)
            VALUES (:id,:actor,:gen,:key,:public,:count)
            ON CONFLICT DO NOTHING RETURNING id""",
            id=uuid4(),
            actor=user.actor,
            gen=user.generation,
            key=proof.credential_id,
            public=proof.credential_public_key,
            count=proof.sign_count,
        ).first()
        if not added:
            raise Denied(409)
        return {"state": "review"}
    if not m.approved or not m.verified:
        raise Denied(403)
    key = auth.query(
        """SELECT k.*,r.id AS review FROM medivault.staff_keys k
        JOIN medivault.staff_reviews r ON r.factor=k.id AND r.member=:mid
        WHERE k.id=:id AND r.approved FOR UPDATE OF k""",
        mid=m.id,
        id=m.factor,
    ).one()
    try:
        proof = webauthn.verify_authentication_response(
            **params,
            credential_public_key=bytes(key.public_key),
            credential_current_sign_count=key.counter,
        )
    except Exception:
        raise Denied(403) from None
    if proof.credential_id != key.credential:
        raise Denied(403)
    auth.query(
        "UPDATE medivault.staff_keys SET counter=:n WHERE id=:id",
        n=proof.new_sign_count,
        id=m.factor,
    )
    token = secrets.token_urlsafe(32)
    auth.query(
        """INSERT INTO medivault.staff_sessions(digest,review,family,expires)
        VALUES (:token,:review,:family,:expires)""",
        token=digest(token),
        review=key.review,
        family=user.family,
        expires=auth.now + 300,
    )
    response.set_cookie(
        COOKIE, token, secure=True, httponly=True, samesite="strict", max_age=300
    )
    return {"state": "unlocked"}


def review(auth, member: UUID, factor: UUID, approve: bool):
    # No HTTP endpoint. The local operator verifies the applicant and the exact key.
    row = auth.query(
        """INSERT INTO medivault.staff_reviews(id,member,factor,approved)
        SELECT :id,m.id,k.id,:approve FROM medivault.staff m
        JOIN medivault.credentials c ON c.user_id=m.actor
        JOIN medivault.staff_keys k ON k.actor=m.actor AND k.generation=c.generation
        WHERE m.id=:mid AND m.status='active' AND k.id=:factor
        ON CONFLICT DO NOTHING RETURNING id""",
        id=uuid4(),
        mid=member,
        factor=factor,
        approve=approve,
    ).first()
    if not row:
        raise Denied(409)
