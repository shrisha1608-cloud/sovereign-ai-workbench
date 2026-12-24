"""Phase 5.6: migrations build the schema the code expects, and upgrade a Phase 2 database without losing data."""
import os
import sqlite3
import subprocess
import sys

from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext

BACKEND = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_schema_has_everything_the_models_need(client):
    from app.database.session import Base, engine
    with engine.connect() as connection:
        context = MigrationContext.configure(connection, opts={"compare_type": True})
        differences = compare_metadata(context, Base.metadata)
    # Columns and tables that older versions used are kept on purpose
    missing = [d for d in differences if not (isinstance(d, tuple) and d[0].startswith("remove_"))]
    assert missing == []


def test_phase_2_database_is_upgraded_in_place(tmp_path):
    path = tmp_path / "old.db"
    db = sqlite3.connect(path)
    with open(os.path.join(BACKEND, "tests", "phase2_schema.sql")) as f:
        db.executescript(f.read())
    db.execute("INSERT INTO users (id, email, hashed_password, full_name, role, department, is_active) VALUES ('u', 'a@b', 'x', 'A', 'ADMIN', 'D', 1)")
    db.execute("INSERT INTO documents (id, filename, filepath, mime_type, size_bytes, owner_id, status, chunk_count) VALUES ('d', 'f.txt', '/x', 'text/plain', 1, 'u', 'INDEXED', 3)")
    db.execute("INSERT INTO audit_logs (id, action, resource, ip_address) VALUES ('l', 'OLD', 'x', '127.0.0.1')")
    db.commit()
    db.close()
    script = ("from app.database.migrate import upgrade; upgrade(); upgrade();"
              "from app.database.session import SessionLocal; from app.database.models import AuditLog;"
              "from app.services.audit_chain import verify_chain;"
              "db = SessionLocal(); db.add(AuditLog(action='NEW', resource='y')); db.commit(); print(verify_chain(db))")
    out = subprocess.run([sys.executable, "-c", script], cwd=BACKEND, env={**os.environ, "DATABASE_URL": f"sqlite:///{path}"},
                         capture_output=True, text=True, timeout=120)
    assert out.returncode == 0, out.stderr[-2000:]
    assert "'ok': True" in out.stdout and "'older_entries': 1" in out.stdout
    db = sqlite3.connect(path)
    assert db.execute("SELECT email FROM users").fetchall() == [("a@b",)]
    assert db.execute("SELECT status FROM documents").fetchall() == [("QUEUED",)]  # must be indexed again with real vectors
    assert db.execute("SELECT count(*) FROM audit_logs").fetchone() == (2,)
