"""Keep authentication outcomes separate from request logs."""

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"


def upgrade():
    database = op.get_bind().scalar(sa.text("SELECT current_database()"))
    role = {"medivault_dev": "medivault_app", "medivault_test": "medivault_test_app"}[database]
    op.execute("""CREATE TABLE medivault.auth_events (
        request_id uuid PRIMARY KEY,
        recorded_at timestamptz NOT NULL DEFAULT clock_timestamp(),
        operation varchar(40) NOT NULL,
        outcome integer NOT NULL CHECK (outcome BETWEEN 200 AND 599))""")
    op.execute(
        f"GRANT INSERT (request_id,operation,outcome) ON medivault.auth_events TO {role}"
    )


def downgrade():
    raise RuntimeError("Audit data removal requires separate approval")
