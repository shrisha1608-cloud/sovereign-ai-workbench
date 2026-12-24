"""Rebuild the search index from the stored files:  python -m app.reindex

Needed after upgrading from a version before Phase 3, after losing the Qdrant
data, or after changing the embedding model. Stop the backend first when Qdrant
runs in folder mode (QDRANT_URL empty), because only one process can open it.
"""
import sys

from app.core.errors import ServiceError
from app.database.models import Document
from app.database.session import SessionLocal
from app.rag.vector_store import vector_store
from app.services.ingestion_service import IngestionService

def main() -> int:
    db = SessionLocal()
    failed = 0
    try:
        for doc in db.query(Document).filter(Document.status.in_(["INDEXED", "FAILED"])).all():
            try:
                IngestionService.process_document(db, doc)
                print(f"OK      {doc.filename}: {doc.chunk_count} chunk(s)")
            except ServiceError as e:
                failed += 1
                print(f"FAILED  {doc.filename}: {e.message}")
    finally:
        db.close()
        vector_store.close()
    return 1 if failed else 0

if __name__ == "__main__":
    sys.exit(main())
