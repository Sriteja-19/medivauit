"""Private requests, operator accountability and aggregate monitoring only."""

import sqlalchemy as sa
from alembic import op

revision = "0014"
down_revision = "0013"


def upgrade():
    database = op.get_bind().scalar(sa.text("SELECT current_database()"))
    role = {"medivault_dev": "medivault_app", "medivault_test": "medivault_test_app"}[database]
    op.execute("""CREATE TABLE medivault.service_cases (
        id uuid PRIMARY KEY, patient uuid NOT NULL REFERENCES medivault.patients,
        kind text NOT NULL CHECK(kind IN ('support','export','erasure','security')),
        created timestamptz NOT NULL DEFAULT clock_timestamp())""")
    op.execute("""CREATE INDEX cases_owner ON medivault.service_cases(patient,created)""")
    op.execute("""CREATE TABLE medivault.case_steps (
        ticket uuid NOT NULL REFERENCES medivault.service_cases,
        revision integer NOT NULL CHECK(revision BETWEEN 1 AND 3),
        status text NOT NULL CHECK(status IN
          ('reviewing','withdrawn','referred','closed','contained')),
        operator_id uuid REFERENCES medivault.staff,
        created timestamptz NOT NULL DEFAULT clock_timestamp(),
        CHECK ((operator_id IS NULL)=(status='withdrawn')),
        PRIMARY KEY(ticket,revision))""")
    op.execute("""CREATE TABLE medivault.operator_actions (
        request_id uuid PRIMARY KEY, member uuid NOT NULL REFERENCES medivault.staff,
        action text NOT NULL CHECK(action IN ('dashboard','export','transition')),
        ticket uuid REFERENCES medivault.service_cases,
        recorded_at timestamptz NOT NULL DEFAULT clock_timestamp())""")
    op.execute("""CREATE VIEW medivault.recent_outcomes WITH (security_barrier=true) AS
        SELECT CASE WHEN outcome>=500 THEN 'failed' WHEN outcome>=400 THEN 'denied'
                    ELSE 'successful' END AS bucket, count(*) AS total
        FROM medivault.auth_events WHERE recorded_at>=now()-interval '24 hours'
        GROUP BY 1""")
    op.execute(f"""GRANT SELECT ON medivault.recent_outcomes TO {role}""")
    op.execute(f"""GRANT SELECT,INSERT(id,patient,kind)
        ON medivault.service_cases TO {role}""")
    op.execute(f"""GRANT SELECT,INSERT(ticket,revision,status,operator_id)
        ON medivault.case_steps TO {role}""")
    op.execute(f"""GRANT INSERT(request_id,member,action,ticket)
        ON medivault.operator_actions TO {role}""")


def downgrade():
    raise RuntimeError("Removing request or operator history requires separate approval")
