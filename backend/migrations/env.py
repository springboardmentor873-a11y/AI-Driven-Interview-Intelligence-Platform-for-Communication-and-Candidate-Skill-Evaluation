from alembic import context
from app.config import settings
from app.db import Base, engine
import app.models  # noqa: F401

target_metadata = Base.metadata


def run_migrations_online():
    with engine.connect() as conn:
        context.configure(connection=conn, target_metadata=target_metadata, compare_type=True,
                          render_as_batch=settings.database_url.startswith("sqlite"))
        with context.begin_transaction():
            context.run_migrations()


run_migrations_online()
