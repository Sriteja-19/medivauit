import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None


def upgrade():
    op.create_table(
        "users",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("login", sa.String(254), nullable=False, unique=True),
        sa.CheckConstraint(
            "login = lower(btrim(login)) AND login <> ''", name="normalized_login"
        ),
        schema="medivault",
    )
    op.create_table(
        "patients",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "user_id",
            sa.Uuid(),
            sa.ForeignKey("medivault.users.id"),
            nullable=False,
            unique=True,
        ),
        schema="medivault",
    )


def downgrade():
    conn = op.get_bind()
    if conn.scalar(
        sa.text("SELECT current_database()")
    ) != "medivault_test" or not conn.info.get("fresh_disposable"):
        raise RuntimeError("Downgrade restricted to a newly created test database")
    op.drop_table("patients", schema="medivault")
    op.drop_table("users", schema="medivault")
