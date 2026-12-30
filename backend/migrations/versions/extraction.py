"""Version-bound encrypted page results and append-only corrections."""

import sqlalchemy as sa
from alembic import op

revision = "0010"
down_revision = "0009"


def upgrade():
    database = op.get_bind().scalar(sa.text("SELECT current_database()"))
    role = {"medivault_dev": "medivault_app", "medivault_test": "medivault_test_app"}[database]
    op.execute("""CREATE TABLE medivault.extractions (
        version_id uuid REFERENCES medivault.record_versions,
        pipeline text NOT NULL, payload bytea NOT NULL,
        created timestamptz NOT NULL DEFAULT clock_timestamp(),
        PRIMARY KEY(version_id,pipeline))""")
    op.execute("""CREATE TABLE medivault.page_corrections (
        version_id uuid NOT NULL, pipeline text NOT NULL,
        page integer NOT NULL CHECK(page BETWEEN 1 AND 100),
        revision integer NOT NULL CHECK(revision>0), payload bytea NOT NULL,
        created timestamptz NOT NULL DEFAULT clock_timestamp(),
        PRIMARY KEY(version_id,pipeline,page,revision),
        FOREIGN KEY(version_id,pipeline) REFERENCES medivault.extractions)""")
    op.execute(f"""GRANT SELECT,INSERT(version_id,pipeline,payload)
        ON medivault.extractions TO {role}""")
    op.execute(f"""GRANT SELECT,INSERT(version_id,pipeline,page,revision,payload)
        ON medivault.page_corrections TO {role}""")


def downgrade():
    raise RuntimeError("Removing extraction history requires separate approval")
