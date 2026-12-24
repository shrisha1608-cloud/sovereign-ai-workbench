from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.access import readable_documents
from app.core.security import get_current_user_payload
from app.database.models import AuditLog, Conversation, Document, InspectionRecord, Machine, Message
from app.database.session import get_db

router = APIRouter(prefix="/api/dashboard", tags=["Dashboard"])

@router.get("/overview")
def get_dashboard_overview(user: dict = Depends(get_current_user_payload), db: Session = Depends(get_db)):
    """Counts of what this user can see, and their recent activity."""
    documents = db.query(Document).filter(readable_documents(user))
    # Audit entries name other people's files, so only administrators see everyone's
    logs = db.query(AuditLog)
    if user["role"] != "ADMIN":
        logs = logs.filter(AuditLog.user_id == user["user_id"])
    return {
        "counts": {
            "documents": documents.count(),
            "machines": db.query(Machine).count(),
            "inspections": db.query(InspectionRecord).filter(InspectionRecord.model_name.isnot(None)).count(),
            "my_questions": db.query(Message).join(Conversation).filter(
                Conversation.user_id == user["user_id"], Message.sender == "user").count(),
        },
        "recent_documents": [
            {"id": d.id, "filename": d.filename, "status": d.status, "security_classification": d.security_classification,
             "uploaded_at": d.uploaded_at}
            for d in documents.order_by(Document.uploaded_at.desc()).limit(5)
        ],
        "recent_activity": [
            {"id": a.id, "action": a.action, "resource": a.resource, "status": a.status, "timestamp": a.timestamp}
            for a in logs.order_by(AuditLog.timestamp.desc()).limit(8)
        ],
    }
