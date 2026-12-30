"""Add local authentication storage. Keep the original user grants unchanged."""

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"


def upgrade():
    name = op.get_bind().scalar(sa.text("SELECT current_database()"))
    role = {"medivault_dev": "medivault_app", "medivault_test": "medivault_test_app"}[name]
    op.execute("""CREATE TABLE medivault.credentials (
        user_id uuid PRIMARY KEY REFERENCES medivault.users(id),
        password_hash text NOT NULL,
        generation integer NOT NULL DEFAULT 1)""")
    op.execute("""CREATE TABLE medivault.challenges (
        id uuid PRIMARY KEY, login varchar(254) NOT NULL,
        purpose text NOT NULL CHECK (purpose IN ('register','reset')),
        generation integer, password_hash text, expires bigint NOT NULL,
        attempts integer NOT NULL DEFAULT 0, used boolean NOT NULL DEFAULT false)""")
    op.execute("""CREATE TABLE medivault.user_sessions (
        id uuid PRIMARY KEY, user_id uuid NOT NULL REFERENCES medivault.credentials(user_id),
        expires bigint NOT NULL, revoked boolean NOT NULL DEFAULT false)""")
    op.execute("CREATE INDEX sessions_user ON medivault.user_sessions(user_id)")
    op.execute("""CREATE TABLE medivault.session_tokens (
        refresh_digest bytea PRIMARY KEY, access_digest bytea UNIQUE NOT NULL,
        family uuid NOT NULL REFERENCES medivault.user_sessions(id),
        expires bigint NOT NULL, spent boolean NOT NULL DEFAULT false)""")
    op.execute("CREATE INDEX tokens_family ON medivault.session_tokens(family)")
    op.execute("""CREATE TABLE medivault.auth_limits (
        bucket bytea PRIMARY KEY, starts bigint NOT NULL, hits integer NOT NULL)""")
    for table, fields in {
        "credentials": "password_hash,generation",
        "challenges": "attempts,used,password_hash",
        "user_sessions": "revoked",
        "session_tokens": "spent",
        "auth_limits": "starts,hits",
    }.items():
        op.execute(f"GRANT SELECT, INSERT, UPDATE ({fields}) ON medivault.{table} TO {role}")


def downgrade():
    raise RuntimeError("Authentication data removal requires separate approval")
