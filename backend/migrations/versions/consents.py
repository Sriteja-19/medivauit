"""Patient decisions for one matched doctor, action and document category."""

import sqlalchemy as sa
from alembic import op

revision = "0007"
down_revision = "0006"


def upgrade():
    database = op.get_bind().scalar(sa.text("SELECT current_database()"))
    role = {"medivault_dev": "medivault_app", "medivault_test": "medivault_test_app"}[database]
    op.execute("""CREATE TABLE medivault.consents (
        id uuid PRIMARY KEY,
        match_id uuid NOT NULL REFERENCES medivault.encounter_drafts(match_id),
        factor uuid NOT NULL REFERENCES medivault.staff_keys,
        purpose text NOT NULL CHECK(purpose IN ('encounter_review','follow_up')),
        action text NOT NULL CHECK(action IN ('read','upload')),
        requested bigint NOT NULL, until_time bigint NOT NULL,
        request_key uuid NOT NULL, fingerprint bytea NOT NULL,
        decision_key uuid, decision_digest bytea,
        state text NOT NULL DEFAULT 'pending'
          CHECK(state IN ('pending','approved','rejected','revoked')),
        decided bigint, expires bigint, revoked bigint,
        version_id uuid REFERENCES medivault.record_versions,
        contribution uuid UNIQUE REFERENCES medivault.record_versions,
        UNIQUE(factor,request_key), UNIQUE(match_id,action),
        CHECK(until_time>requested AND until_time<=requested+86400),
        CHECK(expires IS NULL OR (expires<=until_time AND expires>decided)),
        CHECK((state='revoked')=(revoked IS NOT NULL)),
        CHECK((state='pending')=(decided IS NULL)),
        CHECK((state IN ('approved','revoked'))=(expires IS NOT NULL)),
        CHECK((action='read' AND state IN ('approved','revoked'))=(version_id IS NOT NULL)),
        CHECK(contribution IS NULL OR (action='upload' AND state IN ('approved','revoked')))
    )""")
    op.execute("""CREATE TABLE medivault.consent_events (
        id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
        consent uuid NOT NULL REFERENCES medivault.consents,
        event text NOT NULL, created_at timestamptz NOT NULL DEFAULT clock_timestamp()
    )""")
    op.execute("""CREATE INDEX consent_history ON medivault.consent_events
        (consent,created_at DESC,id DESC)""")
    op.execute(f"""GRANT SELECT,INSERT,UPDATE(state,decided,expires,revoked,
        version_id,contribution,decision_key,decision_digest)
        ON medivault.consents TO {role}""")
    op.execute(f"GRANT SELECT,INSERT(consent,event) ON medivault.consent_events TO {role}")


def downgrade():
    raise RuntimeError("Consent and audit data removal requires separate approval")
