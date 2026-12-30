"""Minimal local assistant receipts and one rating per response."""

import sqlalchemy as sa
from alembic import op

revision = "0011"
down_revision = "0010"


def upgrade():
    database = op.get_bind().scalar(sa.text("SELECT current_database()"))
    role = {"medivault_dev": "medivault_app", "medivault_test": "medivault_test_app"}[database]
    op.execute("""CREATE TABLE medivault.answer_receipts (
        id uuid PRIMARY KEY, patient uuid NOT NULL REFERENCES medivault.patients,
        version_id uuid NOT NULL REFERENCES medivault.record_versions,
        status text NOT NULL CHECK(status IN ('answered','abstained','conflict')),
        created timestamptz NOT NULL DEFAULT clock_timestamp())""")
    op.execute("""CREATE TABLE medivault.answer_feedback (
        receipt uuid PRIMARY KEY REFERENCES medivault.answer_receipts,
        helpful boolean NOT NULL, created timestamptz NOT NULL DEFAULT clock_timestamp())""")
    op.execute(f"""GRANT SELECT,INSERT(id,patient,version_id,status)
        ON medivault.answer_receipts TO {role}""")
    op.execute(f"""GRANT SELECT,INSERT(receipt,helpful)
        ON medivault.answer_feedback TO {role}""")


def downgrade():
    raise RuntimeError("Removing feedback requires separate approval")
