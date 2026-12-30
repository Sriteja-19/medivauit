"""Time-limited, read-only sharing with named synthetic accounts."""

from uuid import uuid4

from app.modules import vault
from app.modules.auth import Denied, password_work
from app.modules.consent import fingerprint, now, request_key
from app.modules.staff import identity

RELATION = """SELECT g.*,p.user_id AS owner,u.login AS sender,b.login AS recipient_login,
    c.generation AS current_generation
    FROM medivault.caregivers g JOIN medivault.patients p ON p.id=g.patient
    JOIN medivault.users u ON u.id=p.user_id
    JOIN medivault.users b ON b.id=g.recipient
    JOIN medivault.credentials c ON c.user_id=g.recipient"""
READY = """SELECT v.id,v.record_id,v.number,r.title,r.category,r.occurred_on,v.mime
    FROM medivault.record_versions v JOIN medivault.records r ON r.id=v.record_id
    WHERE r.patient_id=:pid AND v.patient_id=:pid AND r.deleted_at IS NULL
    AND v.state='ready'"""


def event(auth, gid, action, vid=None):
    auth.query(
        """INSERT INTO medivault.caregiver_events(relationship,event,version_id)
        VALUES (:gid,:action,:vid)""",
        gid=gid,
        action=action,
        vid=vid,
    )


def state(auth, row):
    if row.status in ("active", "pending") and (
        row.expires <= now(auth) or row.generation != row.current_generation
    ):
        return "expired"
    return row.status


def reserve_slot(auth, pid):
    # Each transaction owns its slot until commit. A new statement after acquiring
    # the lock sees the last committed occupant at READ COMMITTED isolation.
    for slot in (1, 2):
        if not auth.query(
            """SELECT pg_try_advisory_xact_lock(
            hashtextextended(:key,0))""",
            key=f"caregiver:{pid}:{slot}",
        ).scalar_one():
            continue
        if not auth.query(
            """SELECT 1 FROM medivault.caregivers WHERE patient=:pid
            AND slot=:slot AND status IN ('pending','active')""",
            pid=pid,
            slot=slot,
        ).first():
            return slot
    raise Denied(409)


def invite(auth, request, body):
    actor = identity(auth, request).actor
    pid = auth.query("SELECT id FROM medivault.patients WHERE user_id=:uid", uid=actor).scalar()
    if not pid:
        raise Denied(403)
    auth.limit("family-invite:" + str(actor), 10)
    key = request_key(request)
    previous = auth.query(
        RELATION + " WHERE g.patient=:pid AND g.request_key=:key FOR SHARE OF g",
        pid=pid,
        key=key,
    ).first()
    if previous:
        if previous.fingerprint != fingerprint(body) or state(auth, previous) != "pending":
            raise Denied(409)
        return {"state": "submitted"}
    if len(set(body.version_ids)) != len(body.version_ids):
        raise Denied(422)
    allowed = auth.query(
        READY + " AND v.id=ANY(:ids) FOR SHARE OF r", ids=body.version_ids, pid=pid
    ).all()
    if len(allowed) != len(body.version_ids):
        raise Denied(404)
    recipient = auth.query(
        """SELECT u.id,c.generation FROM medivault.users u
        JOIN medivault.credentials c ON c.user_id=u.id WHERE u.login=:login""",
        login=body.login,
    ).first()
    if not recipient:
        return {"state": "submitted"}
    if recipient.id == actor:
        raise Denied(422)
    start = now(auth)
    auth.query(
        """UPDATE medivault.caregivers g SET status='expired'
        FROM medivault.credentials c WHERE g.recipient=c.user_id AND g.patient=:pid
        AND g.status IN ('pending','active') AND
        (g.expires<=:start OR g.generation!=c.generation)""",
        pid=pid,
        start=start,
    )
    slot = reserve_slot(auth, pid)
    gid = uuid4()
    created = auth.query(
        """INSERT INTO medivault.caregivers
        (id,patient,recipient,generation,slot,created,expires,alerts,request_key,fingerprint)
        VALUES (:gid,:pid,:uid,:generation,:slot,:start,:end,:alerts,:key,:digest)
        ON CONFLICT DO NOTHING RETURNING id""",
        gid=gid,
        pid=pid,
        uid=recipient.id,
        generation=recipient.generation,
        slot=slot,
        start=start,
        end=start + 60 * body.minutes,
        alerts=body.alerts,
        key=key,
        digest=fingerprint(body),
    ).first()
    if not created:
        raise Denied(409)
    for vid in body.version_ids:
        auth.query(
            """INSERT INTO medivault.caregiver_versions(relationship,version_id)
            VALUES (:gid,:vid)""",
            gid=gid,
            vid=vid,
        )
    event(auth, gid, "invited")
    return {"state": "submitted"}


def relationship(auth, request, gid, *, owner=False):
    actor = identity(auth, request).actor
    field = "p.user_id" if owner else "g.recipient"
    row = auth.query(
        RELATION + f" WHERE g.id=:gid AND {field}=:uid FOR UPDATE OF g", gid=gid, uid=actor
    ).first()
    if not row:
        raise Denied(404)
    return row


def scoped(auth, row):
    return [
        dict(v)
        for v in auth.query(
            READY
            + """
        AND EXISTS(SELECT 1 FROM medivault.caregiver_versions s
        WHERE s.relationship=:gid AND s.version_id=v.id)
        ORDER BY r.occurred_on DESC,v.number DESC FOR SHARE OF r""",
            pid=row.patient,
            gid=row.id,
        ).mappings()
    ]


def respond(auth, request, gid, proof=None):
    row = relationship(auth, request, gid)
    if state(auth, row) != "pending":
        raise Denied(409)
    status = "declined"
    if proof is not None:
        auth.limit("family-accept:" + str(row.recipient), 5)
        encoded = auth.query(
            """SELECT password_hash FROM medivault.credentials
            WHERE user_id=:uid AND generation=:gen""",
            uid=row.recipient,
            gen=row.generation,
        ).scalar()
        if not encoded or not password_work(proof.get_secret_value(), encoded):
            event(auth, gid, "verification denied")
            raise Denied(403)
        if not scoped(auth, row) or state(auth, row) != "pending":
            raise Denied(409)
        status = "active"
    auth.query(
        "UPDATE medivault.caregivers SET status=:status WHERE id=:gid", status=status, gid=gid
    )
    event(auth, gid, "accepted" if proof is not None else status)
    return {"state": status}


def revoke(auth, request, gid):
    row = relationship(auth, request, gid, owner=True)
    if row.status == "revoked":
        return
    if state(auth, row) not in ("pending", "active"):
        raise Denied(409)
    auth.query("UPDATE medivault.caregivers SET status='revoked' WHERE id=:gid", gid=gid)
    event(auth, gid, "revoked")


def mute(auth, request, gid, muted):
    row = relationship(auth, request, gid)
    if state(auth, row) != "active" or not row.alerts:
        raise Denied(403)
    auth.query(
        "UPDATE medivault.caregivers SET muted=:muted WHERE id=:gid", muted=muted, gid=gid
    )
    event(auth, gid, "alerts muted" if muted else "alerts enabled")
    return {"muted": muted}


def read(auth, request, gid, vid):
    row = relationship(auth, request, gid)
    if state(auth, row) != "active":
        event(auth, gid, "download denied")
        raise Denied(403)
    version = next((v for v in scoped(auth, row) if v["id"] == vid), None)
    if not version or state(auth, row) != "active":
        event(auth, gid, "download denied")
        raise Denied(404)
    result = vault.download(auth, row.patient, version["record_id"], vid)
    event(auth, gid, "downloaded", vid)
    return result


def overview(auth, request):
    actor = identity(auth, request).actor
    pid = auth.query("SELECT id FROM medivault.patients WHERE user_id=:uid", uid=actor).scalar()
    if not pid:
        raise Denied(403)
    rows = auth.query(
        RELATION
        + """ WHERE g.patient=:pid OR g.recipient=:actor
        ORDER BY g.created DESC,g.id FOR SHARE OF g""",
        pid=pid,
        actor=actor,
    )
    items = []
    for row in rows:
        owner = row.patient == pid
        status = state(auth, row)
        item = {
            "id": row.id,
            "owner": owner,
            "status": status,
            "expires": row.expires,
            "login": row.recipient_login if owner else row.sender,
            "versions": [],
        }
        if status == "active" or (owner and status == "pending"):
            item["versions"] = scoped(auth, row)
        if status == "active" and not owner and row.alerts:
            item["muted"] = row.muted
            if not row.muted and item["versions"]:
                item["alert"] = (
                    "Access ends within an hour."
                    if row.expires - now(auth) <= 3600
                    else ("Shared documents are available.")
                )
        if owner:
            item["alerts"] = row.alerts
        items.append(item)
    choices = auth.query(READY + " ORDER BY r.occurred_on DESC,v.number DESC", pid=pid)
    activity = auth.query(
        """SELECT e.id,e.event,e.created_at,u.login,v.number,r.title
        FROM medivault.caregiver_events e JOIN medivault.caregivers g ON g.id=e.relationship
        JOIN medivault.users u ON u.id=g.recipient
        LEFT JOIN medivault.record_versions v ON v.id=e.version_id AND v.patient_id=g.patient
        LEFT JOIN medivault.records r ON r.id=v.record_id AND r.deleted_at IS NULL
        WHERE g.patient=:pid ORDER BY e.created_at DESC,e.id DESC LIMIT 50""",
        pid=pid,
    )
    return {
        "items": items,
        "choices": [dict(v) for v in choices.mappings()],
        "activity": [dict(e) for e in activity.mappings()],
    }
