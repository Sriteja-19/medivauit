"""Fictional cases only. No patient identifiers, matches or record lookups."""

from uuid import uuid4

from app.modules import staff
from app.modules.auth import Denied

POLICY = "drill-v1"
CASES = {
    "arrival": "allowed",
    "private": "allowed",
    "duplicate_phone": "weak_match",
    "consent": "normal_consent",
    "refusal": "prohibited",
    "revoked": "revoked",
    "unknown": "unknown_policy",
    "disabled": "disabled",
    "audit_outage": "audit_unavailable",
    "clock_outage": "expiry_unavailable",
}


def decision(case, proof, reason):
    matched = proof == "BAND-42" and case != "duplicate_phone"
    if not matched:
        return False, "weak_match"
    if reason != "unresponsive":
        return True, "invalid_reason"
    return True, CASES.get(case, "unknown_policy")


def start(auth, request, body):
    member = staff.privileged(auth, request, body.hospital, "Doctor")
    auth.limit("drill:" + str(member.id), 6)
    family = staff.identity(auth, request).family
    matched, outcome = decision(body.scenario, body.proof, body.reason)
    expires = auth.now + 120 if outcome == "allowed" else None
    notice = outcome == "allowed" and body.scenario == "arrival"
    rid = auth.query(
        """INSERT INTO medivault.drills
        (id,member,family,attempt,scenario,reason,matched,policy,decision,notice,created,expires)
        VALUES (:id,:mid,:family,:attempt,:scenario,:reason,:matched,:policy,:decision,
        :notice,:now,:expires) ON CONFLICT(member,attempt) DO NOTHING RETURNING id""",
        id=uuid4(),
        mid=member.id,
        family=family,
        attempt=body.attempt,
        scenario=body.scenario,
        reason=body.reason,
        matched=matched,
        policy=POLICY,
        decision=outcome,
        notice=notice,
        now=auth.now,
        expires=expires,
    ).scalar()
    if rid is None:
        raise Denied(409)
    if outcome in ("audit_unavailable", "expiry_unavailable"):
        raise Denied(503)
    if outcome not in ("allowed", "normal_consent"):
        raise Denied(403)
    return {"id": rid, "decision": outcome, "expires": expires, "notice": notice}


def read(auth, request, hospital, rid):
    member = staff.privileged(auth, request, hospital, "Doctor")
    family = staff.identity(auth, request).family
    # One atomic insert both consumes the session and records disclosure.
    case = auth.query(
        """INSERT INTO medivault.drill_reads(request_id)
        SELECT id FROM medivault.drills WHERE id=:rid AND member=:mid AND family=:family
        AND matched AND reason='unresponsive' AND decision='allowed' AND policy=:policy
        AND scenario = ANY(:allowed) AND expires>:now
        AND expires>extract(epoch FROM clock_timestamp())
        ON CONFLICT DO NOTHING RETURNING request_id""",
        rid=rid,
        allowed=[key for key, value in CASES.items() if value == "allowed"],
        mid=member.id,
        family=family,
        now=auth.now,
        policy=POLICY,
    ).scalar()
    if case is None:
        raise Denied(403)
    return {"summary": "Training case 42 · Synthetic allergy flag A"}


HISTORY = """SELECT d.id,d.created,d.scenario,d.reason,d.matched,d.decision,d.notice,
    d.policy,d.expires,s.id AS member,r.recorded AS opened,v.outcome,v.recorded AS reviewed,
    (d.expires IS NULL OR d.expires<=:now OR r.recorded IS NOT NULL) AS closed
    FROM medivault.drills d JOIN medivault.staff s ON s.id=d.member
    LEFT JOIN medivault.drill_reads r ON r.request_id=d.id
    LEFT JOIN medivault.drill_reviews v ON v.request_id=d.id
    WHERE s.hospital=:hospital"""


def history(auth, request, hospital):
    staff.privileged(auth, request, hospital, "Admin")
    rows = auth.query(
        HISTORY + " ORDER BY (v.outcome IS NULL) DESC,d.created DESC LIMIT 50",
        hospital=hospital,
        now=auth.now,
    )
    return {"items": [dict(row) for row in rows.mappings()]}


def review(auth, request, body, rid):
    member = staff.privileged(auth, request, body.hospital, "Admin")
    row = auth.query(
        HISTORY + " AND d.id=:rid AND s.actor<>:actor",
        hospital=body.hospital,
        now=auth.now,
        rid=rid,
        actor=staff.identity(auth, request).actor,
    ).first()
    if not row or not row.closed:
        raise Denied(403)
    if not auth.query(
        """INSERT INTO medivault.drill_reviews(request_id,reviewer,outcome)
        VALUES (:rid,:mid,:outcome) ON CONFLICT DO NOTHING RETURNING request_id""",
        rid=rid,
        mid=member.id,
        outcome=body.outcome,
    ).scalar():
        raise Denied(409)
    return {"outcome": body.outcome}
