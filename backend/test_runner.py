"""Self-diagnostic. Uses a temporary database and folder, so it never touches real data."""
import os
import secrets
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def run_checks():
    from app.api.demo import seed_demo_data
    from app.core.security import get_password_hash
    from app.database.models import User
    from app.database.migrate import upgrade
    from app.database.session import SessionLocal, engine
    from app.rag.retrieval import search_passages
    from app.rag.vector_store import vector_store

    upgrade()
    db = SessionLocal()
    print("[1/3] Database tables: OK")

    admin = User(email="diagnostic@localhost", hashed_password=get_password_hash(secrets.token_hex(16)),
                 full_name="Diagnostic", role="ADMIN", department="IT & Security")
    db.add(admin)
    db.commit()
    seed_demo_data(db, owner_id=admin.id)
    print("[2/3] Ingest the demo manual: OK")

    user = {"user_id": admin.id, "role": admin.role, "department": admin.department}
    found = search_passages(db, user, "How hot may the turbine get before shutdown?", top_k=1)
    if not found or "95.0" not in found[0].content:
        sys.exit("[3/3] Search: FAILED")
    print("[3/3] Search: OK, found the shutdown limit")
    vector_store.close()
    db.close()
    engine.dispose()
    print("Database, ingestion and search work. AI models are not checked here.")

if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="sovereign-check-") as tmp:
        os.environ["DATABASE_URL"] = f"sqlite:///{tmp}/check.db"
        os.environ["STORAGE_PATH"] = os.path.join(tmp, "uploads")
        os.environ["DEMO_DATA_PATH"] = os.path.join(tmp, "demo")
        os.environ["QDRANT_URL"] = ""
        os.environ["QDRANT_PATH"] = os.path.join(tmp, "qdrant")
        os.environ["JWT_SECRET"] = secrets.token_hex(32)
        run_checks()
