"""Consent policy for synthetic, named clinician encounters."""

import hashlib
import time
from uuid import UUID, uuid4

from app.modules import staff, vault
from app.modules.auth import Denied

# Patient, tenant, recipient, and category come from immutable encounter relationships.
LINKS = """ FROM medivault.consents g
 JOIN medivault.encounter_drafts d ON d.match_id=g.match_id
 JOIN medivault.staff_matches x ON x.id=d.match_id AND x.member=d.member
 JOIN medivault.staff m ON m.id=x.member AND m.hospital=x.hospital
 JOIN medivault.hospitals h ON h.id=m.hospital
 JOIN medivault.users u ON u.id=m.actor
 JOIN medivault.patients p ON p.id=x.patient
 JOIN medivault.staff_keys k ON k.id=g.factor AND k.actor=m.actor
 JOIN medivault.credentials c ON c.user_id=m.actor
 JOIN medivault.staff_reviews r ON r.member=m.id AND r.factor=k.id"""
FIELDS = """SELECT g.*,x.patient,m.actor,m.hospital,x.member,d.category,
 h.name AS organization,u.login AS doctor,"""
ELIGIBLE = f"""(x.decision IS TRUE AND m.role='Doctor' AND m.status='active'
    AND c.generation=k.generation AND r.approved AND {staff.VERIFIED})"""
QUERY = FIELDS + ELIGIBLE + " AS eligible" + LINKS


def now(auth):
    return max(auth.now, int(time.time()))


def fingerprint(body):
    return hashlib.sha256(body.model_dump_json().encode()).digest()


def request_key(request):
    try:
        return UUID(request.headers.get("idempotency-key", ""))
    except ValueError:
        raise Denied(422) from None


def event(auth, cid, action):
    auth.query(
        """INSERT INTO medivault.consent_events(consent,event)
        VALUES (:cid,:action)""",
        cid=cid,
        action=action,
    )


def state(auth, row):
    if row.state in ("rejected", "revoked"):
        return row.state
    if (row.expires or row.until_time) <= now(auth):
        return "expired"
    if not row.eligible:
        return "inactive"
    if row.contribution:
        return "fulfilled"
    return row.state


def ask(auth, request, body):
    member = staff.privileged(auth, request, body.hospital, "Doctor")
    key = request_key(request)
    previous = auth.query(
        QUERY
        + """ WHERE g.factor=:fid AND g.request_key=:key
        FOR UPDATE OF g""",
        fid=member.factor,
        key=key,
    ).first()
    if previous:
        if previous.member != member.id or previous.fingerprint != fingerprint(body):
            raise Denied(409)
        if state(auth, previous) != "pending":
            raise Denied(409)
        return {"id": previous.id, "state": "pending"}
    start = now(auth)
    cid = uuid4()
    created = auth.query(
        """INSERT INTO medivault.consents
        (id,match_id,factor,purpose,action,requested,until_time,request_key,fingerprint)
        SELECT :cid,x.id,:fid,:purpose,:action,:start,:end,:key,:fingerprint
        FROM medivault.staff_matches x JOIN medivault.encounter_drafts d
        ON d.match_id=x.id AND d.member=x.member
        WHERE x.id=:match AND x.member=:mid AND x.hospital=:hid AND x.decision IS TRUE
        AND x.patient IS NOT NULL AND x.expires>:start
        ON CONFLICT DO NOTHING RETURNING id""",
        cid=cid,
        fid=member.factor,
        purpose=body.purpose,
        action=body.action,
        start=start,
        end=start + 60 * body.minutes,
        key=key,
        fingerprint=fingerprint(body),
        match=body.match_id,
        mid=member.id,
        hid=body.hospital,
    ).first()
    if not created:
        raise Denied(409)
    event(auth, cid, "requested")
    return {"id": cid, "state": "pending"}


def patient_grant(auth, request, cid):
    user = staff.identity(auth, request)
    row = auth.query(
        QUERY + """ WHERE g.id=:cid AND p.user_id=:uid FOR UPDATE OF g""",
        cid=cid,
        uid=user.actor,
    ).first()
    if not row:
        raise Denied(404)
    return row


def ready(auth, row, vid):
    return auth.query(
        """SELECT v.record_id,v.id,v.number,v.mime,r.title,r.occurred_on
        FROM medivault.record_versions v JOIN medivault.records r ON r.id=v.record_id
        WHERE v.patient_id=:pid AND r.patient_id=:pid AND r.category=:category
        AND r.deleted_at IS NULL AND v.state='ready' AND v.id=:vid FOR SHARE OF r""",
        pid=row.patient,
        category=row.category,
        vid=vid,
    ).first()


def decide(auth, request, cid, body):
    row = patient_grant(auth, request, cid)
    key = request_key(request)
    current = state(auth, row)
    if (
        row.decision_key == key
        and row.decision_digest == fingerprint(body)
        and current in ("approved", "rejected")
    ):
        return {"state": current}
    if current != "pending":
        raise Denied(409)
    start = now(auth)
    end = None
    if body.approve:
        if (row.action == "read") != (body.version_id is not None):
            raise Denied(422)
        if body.version_id and not ready(auth, row, body.version_id):
            raise Denied(404)
        if body.minutes and body.minutes * 60 > row.until_time - row.requested:
            raise Denied(422)
        end = min(row.until_time, start + 60 * (body.minutes or 1440))
    elif body.version_id or body.minutes:
        raise Denied(422)
    result = "approved" if body.approve else "rejected"
    auth.query(
        """UPDATE medivault.consents SET state=:result,expires=:end,decided=:start,
        version_id=:vid,decision_key=:key,decision_digest=:digest WHERE id=:id""",
        result=result,
        end=end,
        start=start,
        vid=body.version_id,
        key=key,
        digest=fingerprint(body),
        id=cid,
    )
    event(auth, cid, result)
    return {"state": result}


def revoke(auth, request, cid):
    row = patient_grant(auth, request, cid)
    if row.state == "revoked":
        return
    if row.state != "approved" or row.expires <= now(auth):
        raise Denied(409)
    auth.query(
        """UPDATE medivault.consents SET state='revoked',revoked=:now
        WHERE id=:id""",
        now=now(auth),
        id=cid,
    )
    event(auth, cid, "revoked")


def authorize(auth, request, hospital, cid, action, purpose, vid=None):
    member = staff.privileged(auth, request, hospital, "Doctor")
    row = auth.query(
        QUERY
        + """ WHERE g.id=:cid AND m.id=:mid AND m.hospital=:hid
        AND g.factor=:fid FOR UPDATE OF g""",
        cid=cid,
        mid=member.id,
        hid=hospital,
        fid=member.factor,
    ).first()
    if not row:
        raise Denied(404)
    if (
        not row.eligible
        or row.state != "approved"
        or row.expires <= now(auth)
        or row.action != action
        or row.purpose != purpose
        or row.version_id != vid
    ):
        event(auth, cid, action + " denied")
        raise Denied(403)
    return row


def read(auth, request, hospital, cid, purpose, vid):
    row = authorize(auth, request, hospital, cid, "read", purpose, vid)
    version = ready(auth, row, vid)
    if not version:
        event(auth, cid, "read denied")
        raise Denied(404)
    data = vault.download(auth, row.patient, version.record_id, vid)
    event(auth, cid, "downloaded")
    return data


def contribute(auth, request, hospital, cid, purpose, parsed, schedule):
    row = authorize(auth, request, hospital, cid, "upload", purpose)
    key, meta, data, mime = parsed
    if meta.record_id or meta.category != row.category:
        event(auth, cid, "upload denied")
        raise Denied(403)
    # Serialize with patient uploads and permit only the original request on retry.
    auth.query(
        """SELECT patient_id FROM medivault.patient_profiles
        WHERE patient_id=:pid FOR UPDATE""",
        pid=row.patient,
    ).one()
    if (
        row.contribution
        and not auth.query(
            """SELECT 1 FROM medivault.record_versions
        WHERE id=:vid AND patient_id=:pid AND request_key=:key""",
            vid=row.contribution,
            pid=row.patient,
            key=key,
        ).first()
    ):
        raise Denied(409)
    if row.expires <= now(auth):
        raise Denied(403)
    result = vault.add(
        auth,
        {"patient_id": row.patient},
        key,
        meta,
        data,
        mime,
        schedule,
        contributor=row.actor,
        consent=cid,
    )
    if not row.contribution:
        auth.query(
            "UPDATE medivault.consents SET contribution=:vid WHERE id=:cid",
            vid=result["job_id"],
            cid=cid,
        )
        event(auth, cid, "submitted for scanning")
    return {"state": "submitted"}


def listing(auth, request, hospital=None):
    if hospital:
        member = staff.privileged(auth, request, hospital, "Doctor")
        records = auth.query(
            QUERY
            + """ WHERE m.id=:mid AND g.factor=:fid
            ORDER BY g.requested DESC,g.id DESC FOR SHARE OF g""",
            mid=member.id,
            fid=member.factor,
        )
    else:
        user = staff.identity(auth, request)
        records = auth.query(
            QUERY + """ WHERE p.user_id=:uid ORDER BY g.requested DESC,g.id DESC""",
            uid=user.actor,
        )
    choices = {}
    if not hospital:
        for version in auth.query(
            """SELECT v.id,v.number,r.title,r.category,r.occurred_on
            FROM medivault.record_versions v JOIN medivault.records r ON r.id=v.record_id
            JOIN medivault.patients p ON p.id=r.patient_id
            WHERE p.user_id=:uid AND v.patient_id=p.id AND r.deleted_at IS NULL
            AND v.state='ready' ORDER BY r.occurred_on DESC,r.id,v.number DESC""",
            uid=user.actor,
        ).mappings():
            choices.setdefault(version.category, []).append(dict(version))
    items = []
    for row in records:
        status = state(auth, row)
        item = {
            "id": row.id,
            "action": row.action,
            "category": row.category,
            "purpose": row.purpose,
            "expires": row.expires or row.until_time,
            "state": status,
            "match_id": row.match_id,
        }
        if not hospital:
            item.update(organization=row.organization, doctor=row.doctor)
            if status == "pending":
                item["minutes"] = (row.until_time - row.requested) // 60
                if row.action == "read":
                    item["choices"] = choices.get(row.category, [])
        if row.version_id and (not hospital or status == "approved"):
            version = ready(auth, row, row.version_id)
            if version:
                item["version"] = {
                    "id": version.id,
                    "number": version.number,
                    "title": version.title,
                    "mime": version.mime,
                }
            elif status == "approved":
                item["state"] = "unavailable"
        items.append(item)
    return {"items": items}


def history(auth, request, before=None):
    uid = staff.identity(auth, request).actor
    clause = ""
    if before:
        clause = """ AND (e.created_at,e.id)<(SELECT a.created_at,a.id
        FROM medivault.consent_events a JOIN medivault.consents b ON b.id=a.consent
        JOIN medivault.staff_matches y ON y.id=b.match_id WHERE a.id=:before
        AND y.patient=p.id)"""
    events = (
        auth.query(
            """SELECT e.id,e.created_at,e.event,g.id AS consent,g.action,
        g.purpose,h.name AS organization,u.login AS doctor,d.category,g.version_id"""
            + LINKS
            + """ JOIN medivault.consent_events e ON e.consent=g.id
        WHERE p.user_id=:uid"""
            + clause
            + " ORDER BY e.created_at DESC,e.id DESC LIMIT 21",
            uid=uid,
            before=before,
        )
        .mappings()
        .all()
    )
    return {
        "items": [dict(e) for e in events[:20]],
        "next_cursor": events[19]["id"] if len(events) > 20 else None,
    }
