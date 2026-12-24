from typing import Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from app.database.session import get_db
from app.services.audit_chain import verify_chain
from app.database.models import AuditLog, User
from app.core.security import require_admin

router = APIRouter(prefix="/api/audit-logs", tags=["Audit Logging & Security Compliance"])

@router.get("/verify")
def verify_audit_log(user_payload: dict = Depends(require_admin), db: Session = Depends(get_db)):
    """Check that no entry was changed or removed."""
    return verify_chain(db)

@router.get("")
def get_audit_logs(
    action: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=500),
    user_payload: dict = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """Retrieve security audit logs (ADMIN only)."""
    query = db.query(AuditLog, User.email).outerjoin(User, AuditLog.user_id == User.id)
    if action:
        query = query.filter(AuditLog.action == action)
    return [
        {
            "id": log.id,
            "seq": log.seq,
            "timestamp": log.timestamp,
            "user": email,
            "action": log.action,
            "resource": log.resource,
            "details": log.details,
            "status": log.status
        }
        for log, email in query.order_by(AuditLog.timestamp.desc()).limit(limit)
    ]
