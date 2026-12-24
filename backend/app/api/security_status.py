from datetime import timedelta

from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.auth import _seconds_until_login_allowed
from app.core.config import settings
from app.core.security import require_admin
from app.database.models import AuditLog, User, utcnow
from app.database.session import get_db

router = APIRouter(prefix="/api/security", tags=["Security"])

@router.get("/status")
def get_security_status(user: dict = Depends(require_admin), db: Session = Depends(get_db)):
    """Counted from the accounts and the audit log (ADMIN only)."""
    since = utcnow() - timedelta(hours=24)
    failed = db.query(AuditLog.resource, func.count(AuditLog.id), func.max(AuditLog.timestamp)).filter(
        AuditLog.action == "LOGIN_FAILED", AuditLog.timestamp > since
    ).group_by(AuditLog.resource).order_by(func.count(AuditLog.id).desc()).limit(20).all()
    accounts = [{
        "email": resource.removeprefix("Login:"),
        "failures": count,
        "last_failure": last,
        "locked": _seconds_until_login_allowed(db, resource.removeprefix("Login:")) > 0,
    } for resource, count, last in failed]
    return {
        "failed_logins_24h": db.query(AuditLog).filter(
            AuditLog.action == "LOGIN_FAILED", AuditLog.timestamp > since).count(),
        "accounts_with_failures": accounts,
        "accounts_waiting_or_disabled": db.query(User).filter(User.is_active.is_(False)).count(),
        "active_accounts": db.query(User).filter(User.is_active.is_(True)).count(),
        "administrators": db.query(User).filter(User.is_active.is_(True), User.role == "ADMIN").count(),
        "settings": {
            "external_apis_allowed": settings.ALLOW_EXTERNAL_APIS,
            "demo_mode": settings.DEMO_MODE,
            "debug": settings.DEBUG,
        },
    }
