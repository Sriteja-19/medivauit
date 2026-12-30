"""Synthetic drills only. No patient references or chart capabilities."""

import sqlalchemy as sa
from alembic import op

revision = "0009"
down_revision = "0008"


def upgrade():
    database = op.get_bind().scalar(sa.text("SELECT current_database()"))
    role = {"medivault_dev": "medivault_app", "medivault_test": "medivault_test_app"}[database]
    op.execute("""CREATE TABLE medivault.drills (
        id uuid PRIMARY KEY, member uuid NOT NULL REFERENCES medivault.staff,
        family uuid NOT NULL REFERENCES medivault.user_sessions,
        attempt uuid NOT NULL, UNIQUE(member,attempt),
        scenario text NOT NULL, reason text NOT NULL, matched boolean NOT NULL,
        policy text NOT NULL, decision text NOT NULL, notice boolean NOT NULL,
        created bigint NOT NULL, expires bigint,
        CHECK ((decision='allowed' AND expires IS NOT NULL AND expires=created+120)
            OR (decision<>'allowed' AND expires IS NULL AND NOT notice)))""")
    op.execute("CREATE INDEX drill_history ON medivault.drills(member,created DESC)")
    op.execute("""CREATE TABLE medivault.drill_reads (
        request_id uuid PRIMARY KEY REFERENCES medivault.drills,
        recorded timestamptz NOT NULL DEFAULT clock_timestamp())""")
    op.execute("""CREATE TABLE medivault.drill_reviews (
        request_id uuid PRIMARY KEY REFERENCES medivault.drills,
        reviewer uuid NOT NULL REFERENCES medivault.staff,
        outcome text NOT NULL CHECK(outcome IN ('accepted','escalated')),
        recorded timestamptz NOT NULL DEFAULT clock_timestamp())""")
    op.execute(f"GRANT SELECT,INSERT ON medivault.drills TO {role}")
    op.execute(f"GRANT SELECT,INSERT(request_id) ON medivault.drill_reads TO {role}")
    op.execute(f"""GRANT SELECT,INSERT(request_id,reviewer,outcome)
        ON medivault.drill_reviews TO {role}""")


def downgrade():
    raise RuntimeError("Drill history removal requires separate approval")
