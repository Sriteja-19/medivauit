"""Synthetic organizations. No patient record privileges."""

import sqlalchemy as sa
from alembic import op

revision = "0006"
down_revision = "0005"


def upgrade():
    database = op.get_bind().scalar(sa.text("SELECT current_database()"))
    role = {"medivault_dev": "medivault_app", "medivault_test": "medivault_test_app"}[database]
    op.execute("""CREATE TABLE medivault.hospitals (
        id uuid PRIMARY KEY, name varchar(100) NOT NULL, kind text NOT NULL
        CHECK(kind IN ('Hospital','Clinic')),
        applicant uuid NOT NULL REFERENCES medivault.users,
        created_at timestamptz DEFAULT clock_timestamp() NOT NULL)""")
    op.execute("""CREATE TABLE medivault.staff (
        id uuid PRIMARY KEY, hospital uuid NOT NULL REFERENCES medivault.hospitals,
        actor uuid NOT NULL REFERENCES medivault.users,
        role text NOT NULL CHECK(role IN ('Admin','Doctor','Nurse','Receptionist')),
        status text NOT NULL CHECK(status IN ('invited','active','inactive')),
        expires bigint NOT NULL, UNIQUE(hospital,actor), UNIQUE(hospital,id))""")
    op.execute("""CREATE TABLE medivault.staff_keys (
        id uuid PRIMARY KEY, actor uuid NOT NULL REFERENCES medivault.users,
        generation integer NOT NULL, credential bytea NOT NULL UNIQUE,
        public_key bytea NOT NULL, counter bigint NOT NULL, UNIQUE(actor,generation))""")
    op.execute("""CREATE TABLE medivault.staff_reviews (
        id uuid PRIMARY KEY, member uuid NOT NULL REFERENCES medivault.staff,
        factor uuid NOT NULL REFERENCES medivault.staff_keys,
        approved boolean NOT NULL, reviewed_at timestamptz DEFAULT clock_timestamp() NOT NULL,
        UNIQUE(member,factor))""")
    op.execute("""CREATE TABLE medivault.staff_challenges (
        id uuid PRIMARY KEY, member uuid NOT NULL REFERENCES medivault.staff,
        family uuid NOT NULL REFERENCES medivault.user_sessions, challenge bytea NOT NULL,
        action text NOT NULL CHECK(action IN ('enroll','unlock')),
        expires bigint NOT NULL, used boolean NOT NULL DEFAULT false)""")
    op.execute("""CREATE TABLE medivault.staff_sessions (
        digest bytea PRIMARY KEY, review uuid NOT NULL REFERENCES medivault.staff_reviews,
        family uuid NOT NULL REFERENCES medivault.user_sessions, expires bigint NOT NULL)""")
    op.execute("""CREATE TABLE medivault.staff_matches (
        id uuid PRIMARY KEY, hospital uuid NOT NULL, member uuid NOT NULL,
        patient uuid REFERENCES medivault.patients, expires bigint NOT NULL,
        decision boolean,
        FOREIGN KEY(hospital,member) REFERENCES medivault.staff(hospital,id))""")
    op.execute("""CREATE TABLE medivault.encounter_drafts (
        id uuid PRIMARY KEY, match_id uuid NOT NULL UNIQUE REFERENCES medivault.staff_matches,
        member uuid NOT NULL REFERENCES medivault.staff, category varchar(40) NOT NULL,
        created_at timestamptz DEFAULT clock_timestamp() NOT NULL)""")
    for table, update in {
        "hospitals": None,
        "staff": "status",
        "staff_keys": "counter",
        "staff_reviews": None,
        "staff_challenges": "used",
        "staff_sessions": None,
        "staff_matches": "decision",
        "encounter_drafts": None,
    }.items():
        rights = "SELECT,INSERT" + (f",UPDATE({update})" if update else "")
        op.execute(f"GRANT {rights} ON medivault.{table} TO {role}")
    op.execute("CREATE INDEX staff_actor ON medivault.staff(actor)")
    op.execute("CREATE INDEX match_patient ON medivault.staff_matches(patient,expires)")


def downgrade():
    raise RuntimeError("Organization data removal requires separate approval")
