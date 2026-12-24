import logging
import os
from typing import List
from sqlalchemy.orm import Session
from fastapi import UploadFile
from app.core.access import readable_documents
from app.database.models import Document
from app.rag.vector_store import vector_store
from app.services.upload_service import MIME_TYPES, save_upload

logger = logging.getLogger(__name__)

class DocumentService:
    @staticmethod
    def save_uploaded_file(file: UploadFile, department: str, security_classification: str, user: dict) -> Document:
        stored = save_upload(file, MIME_TYPES)
        return Document(
            filename=stored.filename,
            filepath=stored.path,
            mime_type=stored.mime_type,
            size_bytes=stored.size_bytes,
            department=department,
            security_classification=security_classification,
            owner_id=user["user_id"],
            status="QUEUED",
            chunk_count=0
        )

    @staticmethod
    def list_documents(db: Session, user: dict) -> List[Document]:
        return db.query(Document).filter(readable_documents(user)).order_by(Document.uploaded_at.desc()).all()

    @staticmethod
    def delete_document(db: Session, doc: Document) -> None:
        # Vectors first: if the index is down, nothing is deleted and the user can retry
        vector_store.delete_document(doc.id)
        filepath = doc.filepath
        db.delete(doc)
        db.commit()
        try:
            os.remove(filepath)
        except FileNotFoundError:
            pass
        except OSError as e:
            logger.error(f"Document deleted, but its file could not be removed: {filepath}: {e}")
