"""Encrypted version storage and guarded scan publication."""

import hashlib
import json
from threading import Lock
from uuid import uuid4

from sqlalchemy import text

from app.database import transaction
from app.modules import storage
from app.modules.auth import Denied

SCAN_LOCK = Lock()
EVENT = """INSERT INTO medivault.record_events(patient_id,record_id,version_id,action)
         VALUES (:pid,:rid,:vid,:action)"""


def event(service, pid, rid, vid, action):
    service.query(EVENT, pid=pid, rid=rid, vid=vid, action=action)


def process(engine, pid, rid, vid):
    # Avoid keeping an open database transaction during external scanner work.
    with SCAN_LOCK:
        params = {"pid": pid, "rid": rid, "vid": vid}
        with transaction(engine) as db:
            row = db.execute(
                text("""
                SELECT v.payload,v.checksum,v.mime FROM medivault.record_versions v
                JOIN medivault.records r ON r.id=v.record_id
                WHERE v.id=:vid AND r.id=:rid AND r.patient_id=:pid
                AND r.deleted_at IS NULL AND v.state='pending'
            """),
                params,
            ).first()
        if not row:
            return
        try:
            verdict = storage.scan(storage.verified(row.payload, row.checksum), row.mime)
        except OSError:
            verdict = "blocked"
        with transaction(engine) as db:
            exists = db.scalar(
                text("""SELECT id FROM medivault.records WHERE id=:rid
                AND patient_id=:pid AND deleted_at IS NULL FOR UPDATE"""),
                params,
            )
            if not exists:
                return
            changed = db.scalar(
                text("""UPDATE medivault.record_versions SET state=:state
                WHERE id=:vid AND patient_id=:pid AND record_id=:rid AND state='pending'
                RETURNING id"""),
                {**params, "state": verdict},
            )
            if changed:
                db.execute(text(EVENT), {**params, "action": verdict})


def record(service, pid, rid):
    row = (
        service.query(
            """SELECT id,title,category,occurred_on FROM medivault.records
        WHERE id=:rid AND patient_id=:pid AND deleted_at IS NULL""",
            rid=rid,
            pid=pid,
        )
        .mappings()
        .first()
    )
    if not row:
        raise Denied(404)
    return dict(row)


def add(service, profile, key, meta, data, mime, schedule, *, contributor=None, consent=None):
    pid = profile["patient_id"]
    checksum = hashlib.sha256(data).digest()
    parts = [meta.model_dump(mode="json"), mime, checksum.hex()]
    if contributor:
        parts.extend([str(contributor), str(consent)])
    fingerprint = hashlib.sha256(json.dumps(parts, sort_keys=True).encode()).digest()
    previous = service.query(
        """SELECT id,record_id,fingerprint,state
        FROM medivault.record_versions WHERE patient_id=:pid AND request_key=:key""",
        pid=pid,
        key=key,
    ).first()
    if previous:
        record(service, pid, previous.record_id)
        if previous.fingerprint != fingerprint:
            raise Denied(409)
        return {"id": previous.record_id, "job_id": previous.id, "state": previous.state}
    duplicate = service.query(
        """SELECT 1 FROM medivault.record_versions v
        JOIN medivault.records r ON r.id=v.record_id WHERE v.patient_id=:pid
        AND r.deleted_at IS NULL AND v.checksum=:checksum AND v.state!='rejected'""",
        pid=pid,
        checksum=checksum,
    ).first()
    if duplicate:
        raise Denied(409)
    rid = meta.record_id or uuid4()
    if meta.record_id:
        parent = record(service, pid, rid)
        if (parent["title"], parent["category"], parent["occurred_on"]) != (
            meta.title,
            meta.category,
            meta.occurred_on,
        ):
            raise Denied(409)
    else:
        service.query(
            """INSERT INTO medivault.records(id,patient_id,title,category,occurred_on)
            VALUES (:rid,:pid,:title,:category,:day)""",
            rid=rid,
            pid=pid,
            title=meta.title,
            category=meta.category,
            day=meta.occurred_on,
        )
    vid = uuid4()
    service.query(
        """INSERT INTO medivault.record_versions
        (id,patient_id,record_id,number,uploader,mime,size,checksum,payload,request_key,fingerprint)
        SELECT :vid,:pid,:rid,1+(SELECT count(*) FROM medivault.record_versions
            WHERE record_id=:rid),
        coalesce(CAST(:contributor AS uuid),user_id),:mime,:size,:checksum,
        :payload,:key,:fingerprint
        FROM medivault.patients WHERE id=:pid""",
        vid=vid,
        pid=pid,
        rid=rid,
        mime=mime,
        contributor=contributor,
        size=len(data),
        checksum=checksum,
        payload=storage.envelope(data),
        key=key,
        fingerprint=fingerprint,
    )
    event(service, pid, rid, vid, "uploaded")
    schedule(pid, rid, vid)
    return {"id": rid, "job_id": vid, "state": "pending"}


def details(service, pid, rid):
    parent = record(service, pid, rid)
    rows = service.query(
        """SELECT id,number,mime,size,created_at,state
        FROM medivault.record_versions WHERE patient_id=:pid AND record_id=:rid
        ORDER BY number DESC""",
        pid=pid,
        rid=rid,
    ).mappings()
    return {**parent, "versions": [dict(row) for row in rows]}


def download(service, pid, rid, vid):
    row = service.query(
        """SELECT v.mime,v.checksum,v.payload,v.number,v.state
        FROM medivault.record_versions v JOIN medivault.records r ON r.id=v.record_id
        WHERE v.id=:vid AND r.id=:rid AND r.patient_id=:pid AND r.deleted_at IS NULL
        FOR SHARE OF r""",
        pid=pid,
        rid=rid,
        vid=vid,
    ).first()
    if not row:
        raise Denied(404)
    if row.state != "ready":
        event(service, pid, rid, vid, "download denied")
        raise Denied(409)
    try:
        data = storage.verified(row.payload, row.checksum)
    except OSError:
        event(service, pid, rid, vid, "integrity failure")
        raise Denied(503) from None
    event(service, pid, rid, vid, "downloaded")
    return row.mime, row.number, data
