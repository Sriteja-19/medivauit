"""Encrypted per-owner records, immutable versions and append-only owner events."""

import sqlalchemy as sa
from alembic import op

revision = "0005"
down_revision = "0004"


def upgrade():
    db = op.get_bind().scalar(sa.text("SELECT current_database()"))
    role = {"medivault_test": "medivault_test_app", "medivault_dev": "medivault_app"}[db]
    op.execute("""CREATE TABLE medivault.records (
        id uuid PRIMARY KEY, patient_id uuid NOT NULL REFERENCES medivault.patients(id),
        title varchar(100) NOT NULL, category varchar(40) NOT NULL, occurred_on date NOT NULL,
        deleted_at timestamptz, UNIQUE(patient_id,id))""")
    op.execute("CREATE INDEX record_dates ON medivault.records(patient_id,occurred_on DESC,id)")
    op.execute("""CREATE TABLE medivault.record_versions (
        id uuid PRIMARY KEY, patient_id uuid NOT NULL, record_id uuid NOT NULL,
        number integer NOT NULL CHECK(number>0),
        uploader uuid NOT NULL REFERENCES medivault.users,
        created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
        mime text NOT NULL CHECK(mime IN ('application/pdf','image/jpeg','image/png')),
        size integer NOT NULL CHECK(size BETWEEN 1 AND 5242880),
        checksum bytea NOT NULL, payload bytea NOT NULL, request_key uuid NOT NULL,
        fingerprint bytea NOT NULL, state text NOT NULL DEFAULT 'pending'
            CHECK(state IN ('pending','ready','blocked','rejected')),
        FOREIGN KEY(patient_id,record_id) REFERENCES medivault.records(patient_id,id),
        UNIQUE(record_id,number), UNIQUE(patient_id,request_key))""")
    op.execute("CREATE INDEX record_hash ON medivault.record_versions(patient_id,checksum)")
    op.execute("""CREATE TABLE medivault.record_events (
        id uuid PRIMARY KEY DEFAULT gen_random_uuid(),patient_id uuid NOT NULL,
        record_id uuid NOT NULL,version_id uuid REFERENCES medivault.record_versions(id),
        action varchar(40) NOT NULL, created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
        FOREIGN KEY(patient_id,record_id) REFERENCES medivault.records(patient_id,id))""")
    op.execute(
        "CREATE INDEX owner_events ON medivault.record_events(patient_id,created_at DESC)"
    )
    op.execute(f"GRANT SELECT,INSERT,UPDATE(deleted_at) ON medivault.records TO {role}")
    op.execute(f"GRANT SELECT,INSERT,UPDATE(state) ON medivault.record_versions TO {role}")
    op.execute(f"""GRANT SELECT,INSERT(patient_id,record_id,version_id,action)
                    ON medivault.record_events TO {role}""")


def downgrade():
    raise RuntimeError("Record removal requires separate approval")
