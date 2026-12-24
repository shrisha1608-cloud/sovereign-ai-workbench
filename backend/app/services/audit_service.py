from typing import List, Optional
from sqlalchemy.orm import Session
from app.database.models import AuditLog

class AuditService:
    @staticmethod
    def log_event(
        db: Session,
        action: str,
        resource: str,
        user_id: Optional[str] = None,
        details: Optional[str] = None,
        ip_address: str = "127.0.0.1",
        status: str = "SUCCESS",
        resource_type: Optional[str] = None,
        resource_id: Optional[str] = None
    ) -> AuditLog:
        log = AuditLog(
            user_id=user_id,
            action=action,
            resource=resource,
            resource_type=resource_type or action,
            resource_id=resource_id,
            details=details,
            ip_address=ip_address,
            status=status
        )
        db.add(log)
        db.commit()
        return log

    @staticmethod
    def list_logs(
        db: Session,
        action: Optional[str] = None,
        user_id: Optional[str] = None,
        limit: int = 100
    ) -> List[AuditLog]:
        query = db.query(AuditLog)
        if action:
            query = query.filter(AuditLog.action == action)
        if user_id:
            query = query.filter(AuditLog.user_id == user_id)
        return query.order_by(AuditLog.timestamp.desc()).limit(limit).all()
