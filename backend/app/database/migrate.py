"""Brings the database to the schema this version needs. Runs at every start."""
import os

from alembic import command
from alembic.config import Config
from sqlalchemy import inspect

from app.database.session import engine
from app.services import audit_chain  # noqa: F401  every entry point migrates first, so every entry point signs its audit entries

BACKEND = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PHASE_2 = "0001"

def upgrade() -> None:
    config = Config()
    config.set_main_option("script_location", os.path.join(BACKEND, "alembic"))
    with engine.begin() as connection:
        config.attributes["connection"] = connection
        tables = inspect(connection).get_table_names()
        if "users" in tables and "alembic_version" not in tables:
            command.stamp(config, PHASE_2)  # created by a release that had no migrations yet
        command.upgrade(config, "head")
