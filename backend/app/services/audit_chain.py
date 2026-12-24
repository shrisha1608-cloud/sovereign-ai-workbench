"""Makes the audit log tamper-evident.

Every entry gets the next number and a fingerprint: an HMAC over its content and the
fingerprint before it. Editing, removing or inserting entries breaks the chain, and
without the key (kept in .env, not in the database) nobody can repair it.

Limit: someone who can write to the database can cut off the newest entries and put
an older copy of `audit_head` back. To notice that, note the latest number and
fingerprint somewhere else from time to time.
"""
import hashlib
import hmac
import json

from sqlalchemy import event, func, insert, select, update
from sqlalchemy.orm import Session

from app.core.config import settings
from app.database.models import AuditHead, AuditLog, generate_uuid, utcnow

START = "0" * 64

def _key() -> bytes:
    if settings.AUDIT_KEY:
        return settings.AUDIT_KEY.encode()
    return hmac.new(settings.JWT_SECRET.encode(), b"audit log", hashlib.sha256).digest()

def _fingerprint(entry: AuditLog, previous: str) -> str:
    content = json.dumps([entry.seq, previous, entry.id, entry.timestamp.isoformat(), entry.user_id, entry.action,
                          entry.resource, entry.details, entry.status])
    return hmac.new(_key(), content.encode(), hashlib.sha256).hexdigest()

@event.listens_for(Session, "before_flush")
def _chain_new_entries(session: Session, *_):
    entries = [o for o in session.new if isinstance(o, AuditLog)]
    if not entries:
        return
    connection = session.connection()
    # The update comes first because it locks the row (or the SQLite file) until this transaction ends
    count = AuditHead.seq + len(entries)
    if not connection.execute(update(AuditHead).where(AuditHead.id == 1).values(seq=count)).rowcount:
        connection.execute(insert(AuditHead).values(id=1, seq=len(entries), hash=START))
    seq, previous = connection.execute(select(AuditHead.seq, AuditHead.hash).where(AuditHead.id == 1)).one()
    for number, entry in enumerate(entries, start=seq - len(entries) + 1):
        entry.id = entry.id or generate_uuid()
        entry.timestamp = entry.timestamp or utcnow()
        entry.status = entry.status or "SUCCESS"
        entry.resource = entry.resource[:255]  # hash what will really be stored
        entry.seq = number
        entry.hash = previous = _fingerprint(entry, previous)
    connection.execute(update(AuditHead).where(AuditHead.id == 1).values(hash=previous))

def verify_chain(db: Session) -> dict:
    """Recalculate every fingerprint in order and stop at the first that does not fit."""
    db.expire_all()
    head = db.get(AuditHead, 1)
    previous, expected, problem = START, 1, None
    for entry in db.query(AuditLog).filter(AuditLog.seq.isnot(None)).order_by(AuditLog.seq).yield_per(1000):
        if entry.seq != expected:
            problem = {"seq": expected, "reason": f"Entry {expected} is missing"}
        elif not hmac.compare_digest(entry.hash or "", _fingerprint(entry, previous)):
            problem = {"seq": entry.seq, "reason": f"Entry {entry.seq} was changed, or was written with another key"}
        if problem:
            break
        previous, expected = entry.hash, expected + 1
    recorded = head.seq if head else 0
    if not problem and (recorded != expected - 1 or (head and head.hash != previous)):
        problem = {"seq": expected, "reason": f"The newest entries are missing: {expected - 1} found, {recorded} were written"}
    return {
        "ok": problem is None,
        "problem": problem,
        "entries": expected - 1,
        "latest_fingerprint": previous,
        "older_entries": db.query(func.count(AuditLog.id)).filter(AuditLog.seq.is_(None)).scalar(),
    }
