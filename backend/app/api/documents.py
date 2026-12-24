from typing import Literal, Optional
from fastapi import APIRouter, Depends, HTTPException, Request, UploadFile, File, Form
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from app.database.session import get_db
from app.database.models import Document, DocumentChunk, AuditLog
from app.core.access import get_readable_document
from app.core.security import get_current_user_payload, require_uploader
from app.services.document_service import DocumentService

router = APIRouter(prefix="/api/documents", tags=["Document Intelligence & RAG"])

def _view(d: Document, user: dict) -> dict:
    return {
        "id": d.id,
        "filename": d.filename,
        "mime_type": d.mime_type,
        "size_bytes": d.size_bytes,
        "department": d.department,
        "security_classification": d.security_classification,
        "status": d.status,
        "error": d.error,
        "chunk_count": d.chunk_count,
        "uploaded_at": d.uploaded_at,
        "can_delete": d.owner_id == user["user_id"] or user["role"] == "ADMIN"
    }

@router.post("/upload", status_code=202)
def upload_document(
    request: Request,
    file: UploadFile = File(...),
    department: Optional[str] = Form(None),
    security_classification: Literal["PUBLIC", "INTERNAL", "RESTRICTED", "CONFIDENTIAL"] = Form("CONFIDENTIAL"),
    user_payload: dict = Depends(require_uploader),
    db: Session = Depends(get_db)
):
    """Upload PDF, DOCX, TXT, CSV, XLSX, PNG, JPG file. It is indexed in the background.

    The document belongs to the uploader's department unless an administrator picks another one.
    """
    department = department or user_payload["department"]
    if department != user_payload["department"] and user_payload["role"] != "ADMIN":
        raise HTTPException(status_code=403, detail="You can only upload to your own department")
    doc = DocumentService.save_uploaded_file(file, department, security_classification, user=user_payload)
    db.add(doc)
    db.commit()
    db.refresh(doc)

    db.add(AuditLog(
        user_id=user_payload["user_id"],
        action="DOCUMENT_UPLOAD",
        resource=f"Doc:{doc.filename}",
        details=f"{doc.size_bytes} bytes, {security_classification}"
    ))
    db.commit()
    request.app.state.worker.notify()
    return _view(doc, user_payload)

@router.get("")
def list_documents(user_payload: dict = Depends(get_current_user_payload), db: Session = Depends(get_db)):
    """List the documents this user may read."""
    return [_view(d, user_payload) for d in DocumentService.list_documents(db, user_payload)]

@router.get("/{document_id}")
@router.get("/{document_id}/status")
@router.get("/{document_id}/metadata")
def get_document(document_id: str, user_payload: dict = Depends(get_current_user_payload), db: Session = Depends(get_db)):
    """One document, including whether it is indexed yet."""
    return _view(get_readable_document(db, user_payload, document_id), user_payload)

@router.post("/{document_id}/retry", status_code=202)
def retry_document(request: Request, document_id: str, user_payload: dict = Depends(get_current_user_payload), db: Session = Depends(get_db)):
    """Queue a failed document again (owner or administrator only)."""
    doc = get_readable_document(db, user_payload, document_id)
    if doc.owner_id != user_payload["user_id"] and user_payload["role"] != "ADMIN":
        raise HTTPException(status_code=403, detail="Only the owner or an administrator can do this")
    if doc.status != "FAILED":
        raise HTTPException(status_code=409, detail="Only a failed document can be tried again")
    doc.status, doc.error, doc.attempts = "QUEUED", None, 0
    db.commit()
    request.app.state.worker.notify()
    return _view(doc, user_payload)

@router.get("/{document_id}/chunks")
def get_document_chunks(document_id: str, user_payload: dict = Depends(get_current_user_payload), db: Session = Depends(get_db)):
    """Retrieve indexed text chunks for a given document."""
    get_readable_document(db, user_payload, document_id)
    chunks = db.query(DocumentChunk).filter(DocumentChunk.document_id == document_id).order_by(DocumentChunk.chunk_index.asc()).all()
    return [
        {
            "chunk_index": c.chunk_index,
            "page_number": c.page_number,
            "section_title": c.section_title,
            "content": c.content
        }
        for c in chunks
    ]

@router.get("/{document_id}/file")
def download_document(document_id: str, user_payload: dict = Depends(get_current_user_payload), db: Session = Depends(get_db)):
    """Download the original file."""
    doc = get_readable_document(db, user_payload, document_id)
    return FileResponse(
        doc.filepath,
        filename=doc.filename,  # sent as an attachment, never rendered in the page
        media_type="application/octet-stream",
        headers={"X-Content-Type-Options": "nosniff"}
    )

@router.delete("/{document_id}")
def delete_document(document_id: str, user_payload: dict = Depends(get_current_user_payload), db: Session = Depends(get_db)):
    """Delete a document and its chunks (owner or administrator only)."""
    doc = get_readable_document(db, user_payload, document_id)
    if doc.owner_id != user_payload["user_id"] and user_payload["role"] != "ADMIN":
        raise HTTPException(status_code=403, detail="Only the owner or an administrator can delete this document")
    if doc.status == "PROCESSING":
        raise HTTPException(status_code=409, detail="This document is being indexed. Try again in a moment.")
    filename = doc.filename
    DocumentService.delete_document(db, doc)

    db.add(AuditLog(
        user_id=user_payload["user_id"],
        action="DOCUMENT_DELETE",
        resource=f"Doc:{document_id}",
        details=f"Deleted {filename}"
    ))
    db.commit()

    return {"message": f"Document {document_id} deleted successfully."}
