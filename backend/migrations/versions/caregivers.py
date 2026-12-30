"""Bounded caregiver relationships and read-only version scope."""

import sqlalchemy as sa
from alembic import op

revision = "0008"
down_revision = "0007"


def upgrade():
    database = op.get_bind().scalar(sa.text("SELECT current_database()"))
    role = {"medivault_dev": "medivault_app", "medivault_test": "medivault_test_app"}[database]
    op.execute("""CREATE TABLE medivault.caregivers (
        id uuid PRIMARY KEY, patient uuid NOT NULL REFERENCES medivault.patients,
        recipient uuid NOT NULL REFERENCES medivault.users, generation integer NOT NULL,
        slot smallint NOT NULL CHECK (slot IN (1,2)),
        status text NOT NULL DEFAULT 'pending'
          CHECK(status IN ('pending','active','declined','revoked','expired')),
        created bigint NOT NULL, expires bigint NOT NULL,
        CHECK(expires>created AND expires<=created+86400),
        alerts boolean NOT NULL, muted boolean NOT NULL DEFAULT false,
        request_key uuid NOT NULL, fingerprint bytea NOT NULL,
        UNIQUE(patient,request_key))""")
    for field in ("slot", "recipient"):
        op.execute(f"""CREATE UNIQUE INDEX live_caregiver_{field}
            ON medivault.caregivers(patient,{field}) WHERE status IN ('pending','active')""")
    op.execute("CREATE INDEX caregiver_inbox ON medivault.caregivers(recipient,created DESC)")
    op.execute("""CREATE TABLE medivault.caregiver_versions (
        relationship uuid NOT NULL REFERENCES medivault.caregivers,
        version_id uuid NOT NULL REFERENCES medivault.record_versions,
        PRIMARY KEY(relationship,version_id))""")
    op.execute("""CREATE TABLE medivault.caregiver_events (
        id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
        relationship uuid NOT NULL REFERENCES medivault.caregivers,
        event text NOT NULL, version_id uuid REFERENCES medivault.record_versions,
        created_at timestamptz NOT NULL DEFAULT clock_timestamp())""")
    op.execute("""CREATE INDEX caregiver_activity ON medivault.caregiver_events
        (relationship,created_at DESC)""")
    op.execute(f"""GRANT SELECT,INSERT,UPDATE(status,muted)
        ON medivault.caregivers TO {role}""")
    op.execute(f"GRANT SELECT,INSERT ON medivault.caregiver_versions TO {role}")
    op.execute(f"""GRANT SELECT,INSERT(relationship,event,version_id)
        ON medivault.caregiver_events TO {role}""")


def downgrade():
    raise RuntimeError("Caregiver and audit data removal requires separate approval")
