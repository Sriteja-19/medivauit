"""Local owner policy reminders, claim checklists and private preference history."""

import sqlalchemy as sa
from alembic import op

revision = "0012"
down_revision = "0011"


def upgrade():
    database = op.get_bind().scalar(sa.text("SELECT current_database()"))
    role = {"medivault_dev": "medivault_app", "medivault_test": "medivault_test_app"}[database]
    op.execute("""CREATE TABLE medivault.insurance_policies (
        id uuid PRIMARY KEY, patient uuid NOT NULL REFERENCES medivault.patients,
        insurer varchar(60) NOT NULL, reference varchar(32) NOT NULL,
        expires date NOT NULL, reminders boolean NOT NULL DEFAULT false,
        revision integer NOT NULL DEFAULT 1 CHECK (revision>0),
        UNIQUE(patient, reference))""")
    op.execute("""CREATE TABLE medivault.insurance_claims (
        id uuid PRIMARY KEY, policy uuid NOT NULL REFERENCES medivault.insurance_policies,
        reference varchar(32) NOT NULL, stage text NOT NULL DEFAULT 'preparing'
        CHECK (stage IN ('preparing','review','closed')),
        revision integer NOT NULL DEFAULT 1 CHECK (revision>0),
        UNIQUE(policy,reference))""")
    op.execute("""CREATE TABLE medivault.insurance_claim_documents (
        claim uuid NOT NULL REFERENCES medivault.insurance_claims,
        version_id uuid NOT NULL REFERENCES medivault.record_versions,
        PRIMARY KEY(claim,version_id))""")
    op.execute("""CREATE TABLE medivault.organ_donation_preferences (
        patient uuid NOT NULL REFERENCES medivault.patients,
        revision integer NOT NULL CHECK (revision>0),
        preference text NOT NULL CHECK (preference IN ('interested','decline','unset')),
        created timestamptz NOT NULL DEFAULT clock_timestamp(),
        PRIMARY KEY(patient,revision))""")
    op.execute(f"""GRANT SELECT,INSERT(id,patient,insurer,reference,expires,reminders),
        UPDATE(expires,reminders,revision) ON medivault.insurance_policies TO {role}""")
    op.execute(f"""GRANT SELECT,INSERT(id,policy,reference),UPDATE(stage,revision)
        ON medivault.insurance_claims TO {role}""")
    op.execute(f"""GRANT SELECT,INSERT ON medivault.insurance_claim_documents TO {role}""")
    op.execute(f"""GRANT SELECT,INSERT(patient,revision,preference)
        ON medivault.organ_donation_preferences TO {role}""")


def downgrade():
    raise RuntimeError("Removing policy and preference history requires separate approval")
