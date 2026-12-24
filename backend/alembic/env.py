import os
import sys

from alembic import context

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import models  # noqa: E402,F401  registers the tables
from app.database.session import Base, engine  # noqa: E402

def run(connection) -> None:
    # SQLite cannot alter a column in place, so batch mode copies the table
    context.configure(connection=connection, target_metadata=Base.metadata, render_as_batch=True, compare_type=True)
    with context.begin_transaction():
        context.run_migrations()

if context.is_offline_mode():
    raise SystemExit("Offline mode is not supported. Run the migrations against a database.")

existing = context.config.attributes.get("connection")
if existing is not None:
    run(existing)
else:
    with engine.connect() as new_connection:
        run(new_connection)
        new_connection.commit()
