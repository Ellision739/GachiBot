from alembic import context
from sqlalchemy import create_engine

from database.models import Base


def migrate(connection):
    context.configure(connection=connection, target_metadata=Base.metadata, render_as_batch=True)
    with context.begin_transaction():
        context.run_migrations()


connection = context.config.attributes.get("connection")
if connection is not None:
    migrate(connection)
else:
    from config import config
    from database.session import database_url

    engine = create_engine(database_url(config.data_dir))
    with engine.begin() as conn:
        migrate(conn)
    engine.dispose()
