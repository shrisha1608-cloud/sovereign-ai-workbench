"""Who may read which document. Every document read and every retrieval goes through here."""
from typing import Iterable, Optional, Set

from fastapi import HTTPException
from sqlalchemy import and_, or_
from sqlalchemy.orm import Session

from app.database.models import Document

CLASSIFICATIONS = ["PUBLIC", "INTERNAL", "RESTRICTED", "CONFIDENTIAL"]  # least to most sensitive

# The most sensitive classification each role may read in its own department.
# A role that is missing here can read PUBLIC documents only.
ROLE_CLEARANCE = {
    "VIEWER": "INTERNAL",
    "OPERATOR": "RESTRICTED",
    "INSPECTOR": "RESTRICTED",
    "ENGINEER": "CONFIDENTIAL",
    "MANAGER": "CONFIDENTIAL",
}

def readable_documents(user: dict):
    """SQL condition: PUBLIC, or the user's own, or same department within clearance. ADMIN reads all."""
    if user["role"] == "ADMIN":
        return Document.id.isnot(None)
    clearance = ROLE_CLEARANCE.get(user["role"], "PUBLIC")
    allowed = CLASSIFICATIONS[:CLASSIFICATIONS.index(clearance) + 1]
    return or_(
        Document.security_classification == "PUBLIC",
        Document.owner_id == user["user_id"],
        and_(Document.department == user["department"], Document.security_classification.in_(allowed)),
    )

def readable_document_ids(db: Session, user: dict, department: Optional[str] = None) -> Set[str]:
    """Checked against the database on every search, so deleted or reclassified
    documents stop being retrieved at once."""
    query = db.query(Document.id).filter(readable_documents(user))
    if department:
        query = query.filter(Document.department == department)
    return {row.id for row in query}

def get_readable_document(db: Session, user: dict, document_id: str) -> Document:
    doc = db.get(Document, document_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    if not db.query(Document.id).filter(Document.id == document_id, readable_documents(user)).first():
        raise HTTPException(status_code=403, detail="You do not have access to this document")
    return doc

def require_readable(db: Session, user: dict, document_ids: Iterable[str]) -> Set[str]:
    """Check that chat attachments are documents (by id, never a path) the user may read."""
    wanted = set(document_ids)
    found = {row.id for row in db.query(Document.id).filter(Document.id.in_(wanted), readable_documents(user))}
    if wanted - found:
        raise HTTPException(status_code=403, detail="An attachment is not a document you have access to")
    return found
