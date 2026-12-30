"""Synchronous development-only test provider. There is no public webhook."""

import hashlib
import hmac
import json
import secrets
from uuid import uuid4

from app.modules.auth import Denied

# Only in-process mock deliveries are valid. Restarting discards the signing key.
_SIGNER = secrets.token_bytes(32)
DAY = 86400


def encode(event):
    return json.dumps(event, sort_keys=True, default=str, separators=(",", ":")).encode()


def sign(event):
    return hmac.digest(_SIGNER, encode(event), "sha256")


def clock(auth):
    return auth.now


def history(auth, patient, hospital):
    return (
        auth.query(
            """SELECT id,action,plan,revision,started,ends,amount,invoice
        FROM medivault.payment_events WHERE patient=:patient OR hospital=:hospital
        ORDER BY revision DESC""",
            patient=patient,
            hospital=hospital,
        )
        .mappings()
        .all()
    )


def plan(auth, code):
    row = (
        auth.query(
            """SELECT code,price_inr,trial_days,term_days,claim_limit
        FROM medivault.subscription_plans WHERE code=:code""",
            code=code,
        )
        .mappings()
        .first()
    )
    if not row:
        raise Denied(503)
    return dict(row)


def state(rows, now):
    if not rows:
        return "basic"
    latest = rows[0]
    if latest["action"] == "refund":
        return "refunded"
    if latest["action"] == "cancel":
        return "cancelled"
    if latest["ends"] <= now:
        return "expired"
    return "trial" if latest["action"] == "trial" else "active"


def claim_limit(auth, pid):
    latest = (
        auth.query(
            """SELECT action,ends FROM medivault.payment_events
        WHERE patient=:pid ORDER BY revision DESC LIMIT 1""",
            pid=pid,
        )
        .mappings()
        .all()
    )
    paid = state(latest, clock(auth)) in ("active", "trial")
    return plan(auth, "Plus" if paid else "Basic")["claim_limit"]


def summary(auth, patient, hospital, code):
    rows = history(auth, patient, hospital)
    now = clock(auth)
    status = state(rows, now)
    offer = plan(auth, code)
    latest = rows[0] if rows else None
    invoices = []
    refunded = {row["invoice"] for row in rows if row["action"] == "refund"}
    for row in rows:
        if row["action"] == "checkout":
            invoices.append(
                {
                    "id": row["id"],
                    "issued": row["started"],
                    "ends": row["ends"],
                    "amount": row["amount"],
                    "plan": row["plan"],
                    "refunded": row["id"] in refunded,
                }
            )
    actions = []
    if not rows and offer["trial_days"]:
        actions.append("trial")
    if status in ("trial", "active"):
        actions.append("cancel")
    if latest and latest["action"] == "cancel" and latest["invoice"] and latest["ends"] > now:
        actions.append("refund")
    elif status != "active":
        actions.append("checkout")
    return {
        "mock": True,
        "account": patient or hospital,
        "offer": offer,
        "status": status,
        "basic_limit": plan(auth, "Basic")["claim_limit"] if patient else None,
        "current": code if status in ("active", "trial") else "Basic",
        "revision": latest["revision"] if latest else 0,
        "ends": latest["ends"] if latest else None,
        "actions": actions,
        "invoices": invoices,
    }


def deliver(auth, event, signature):
    if auth.environment not in ("development", "test") or not hmac.compare_digest(
        signature, hmac.digest(_SIGNER, encode(event), "sha256")
    ):
        raise Denied(403)
    inserted = auth.query(
        """INSERT INTO medivault.payment_events
        (id,actor,patient,hospital,revision,request_key,digest,plan,action,amount,
        started,ends,invoice)
        VALUES (:id,:actor,:patient,:hospital,:revision,:request_key,:digest,:plan,
        :action,:amount,:started,:ends,:invoice) ON CONFLICT DO NOTHING""",
        **event,
    )
    if not inserted.rowcount:
        raise Denied(409)


def change(auth, actor, patient, hospital, code, key, body):
    # Authorization and the profile or membership lock precede even duplicate responses.
    digest = hashlib.sha256(
        encode([actor, patient, hospital, code, body.model_dump()])
    ).hexdigest()
    prior = auth.query(
        """SELECT digest,id FROM medivault.payment_events
        WHERE actor=:actor AND request_key=:key""",
        actor=actor,
        key=key,
    ).first()
    if prior:
        if prior.digest != digest:
            raise Denied(409)
        return {"event": prior.id}
    view = summary(auth, patient, hospital, code)
    action = body.action
    if body.revision != view["revision"] or action not in view["actions"]:
        raise Denied(409)
    offer = view["offer"]
    now = clock(auth)
    amount = 0
    invoice = None
    if action in ("trial", "checkout"):
        days = offer["trial_days"] if action == "trial" else offer["term_days"]
        amount = offer["price_inr"] if action == "checkout" else 0
        if body.days != days or body.amount != amount:
            raise Denied(409)
        ends = now + days * DAY
    else:
        ends = view["ends"]
        if action == "refund" or view["status"] == "active":
            purchase = view["invoices"][0]
            invoice = purchase["id"]
            if action == "refund":
                amount = purchase["amount"]
        if body.amount != amount or body.days != 0:
            raise Denied(409)
    event = dict(
        id=uuid4(),
        actor=actor,
        patient=patient,
        hospital=hospital,
        revision=view["revision"] + 1,
        request_key=key,
        digest=digest,
        plan=code,
        action=action,
        amount=amount,
        started=now,
        ends=ends,
        invoice=invoice,
    )
    deliver(auth, event, sign(event))
    return {"event": event["id"]}
