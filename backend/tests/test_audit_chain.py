"""Phase 5.6: changing, removing or inserting audit entries is detected."""
from concurrent.futures import ThreadPoolExecutor

import pytest
from sqlalchemy import text

from app.database.models import AuditLog
from app.database.session import SessionLocal
from app.services.audit_chain import verify_chain


@pytest.fixture()
def entries(client, make_user):
    """Three entries of our own at the end of the chain. The database is restored afterwards."""
    with SessionLocal() as db:
        for i in range(3):
            db.add(AuditLog(action="TEST", resource=f"Entry:{i}", details="original"))
            db.commit()
        rows = db.execute(text("SELECT seq FROM audit_logs WHERE seq IS NOT NULL ORDER BY seq DESC LIMIT 3")).scalars().all()
        assert verify_chain(db)["ok"]
    return rows[::-1]


def tamper(sql, undo, **params):
    """Change the table behind the application's back, verify, and put it back."""
    with SessionLocal() as db:
        saved = db.execute(text("SELECT * FROM audit_logs WHERE seq = :seq"), params).mappings().one()
        db.execute(text(sql), params)
        db.commit()
        result = verify_chain(db)
        undo(db, saved)
        db.commit()
        assert verify_chain(db)["ok"]
    return result


def test_edited_entry_is_detected(entries):
    result = tamper("UPDATE audit_logs SET details = 'changed' WHERE seq = :seq",
                    lambda db, row: db.execute(text("UPDATE audit_logs SET details = 'original' WHERE seq = :seq"), row), seq=entries[1])
    assert result["ok"] is False and result["problem"]["seq"] == entries[1]


def test_removed_entries_are_detected(entries):
    def restore(db, row):
        names = ", ".join(row.keys())
        db.execute(text(f"INSERT INTO audit_logs ({names}) VALUES ({', '.join(':' + k for k in row.keys())})"), dict(row))
    for seq in (entries[1], entries[2]):  # in the middle, and the newest one
        result = tamper("DELETE FROM audit_logs WHERE seq = :seq", restore, seq=seq)
        assert result["ok"] is False and "missing" in result["problem"]["reason"]


def test_a_chain_rebuilt_without_the_key_is_detected(entries):
    import hashlib
    result = tamper("UPDATE audit_logs SET details = 'changed', hash = :hash WHERE seq = :seq",
                    lambda db, row: db.execute(text("UPDATE audit_logs SET details = :details, hash = :hash WHERE seq = :seq"), row),
                    seq=entries[2], hash=hashlib.sha256(b"guess").hexdigest())
    assert result["ok"] is False


def test_parallel_writes_keep_one_chain(client, make_user):
    def write(i):
        with SessionLocal() as db:
            db.add(AuditLog(action="PARALLEL", resource=str(i)))
            db.commit()
    with ThreadPoolExecutor(8) as pool:
        list(pool.map(write, range(40)))
    with SessionLocal() as db:
        assert verify_chain(db)["ok"]


def test_verify_endpoint(client, make_user):
    assert client.get("/api/audit-logs/verify", headers=make_user().headers).status_code == 403
    data = client.get("/api/audit-logs/verify", headers=make_user("ADMIN").headers).json()
    assert data["ok"] is True and data["entries"] > 0 and len(data["latest_fingerprint"]) == 64
