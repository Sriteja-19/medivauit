from alembic import context

from app.models import Base

connection = context.config.attributes["connection"]
context.configure(
    connection=connection,
    target_metadata=Base.metadata,
    version_table_schema="medivault",
    include_schemas=True,
)
with context.begin_transaction():
    context.run_migrations()
