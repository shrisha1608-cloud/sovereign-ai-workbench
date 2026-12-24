"""Indexes uploaded documents in the background, one at a time.

The queue is the documents table itself (status QUEUED), so nothing is lost when the
server stops. Run a single backend process: recovery assumes no other worker is busy.
"""
import logging
import threading

from sqlalchemy import update

from app.core.errors import ServiceError
from app.database.models import AuditLog, Document
from app.database.session import SessionLocal
from app.services.ingestion_service import IngestionService

logger = logging.getLogger(__name__)

MAX_ATTEMPTS = 3

class IngestionWorker:
    def __init__(self):
        self._wake = threading.Event()
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, name="ingestion", daemon=True)

    def start(self) -> None:
        self.recover()
        self._thread.start()

    def stop(self) -> None:
        """Finish the current document if that is quick. Otherwise the next start does it again."""
        self._stop.set()
        self._wake.set()
        self._thread.join(timeout=20)

    def notify(self) -> None:
        self._wake.set()

    @staticmethod
    def recover() -> None:
        """Put documents back in the queue that were being indexed when the server stopped."""
        with SessionLocal() as db:
            for doc in db.query(Document).filter_by(status="PROCESSING"):
                if doc.attempts >= MAX_ATTEMPTS:
                    doc.status = "FAILED"
                    doc.error = "The server stopped each time it tried to index this file."
                else:
                    doc.status = "QUEUED"
            db.commit()

    def _run(self) -> None:
        while not self._stop.is_set():
            self._wake.clear()
            try:
                while not self._stop.is_set() and self._process_next():
                    pass
            except Exception:  # the database may be away for a moment; the queue is still there
                logger.exception("The ingestion worker could not read its queue")
            self._wake.wait(timeout=5)

    @staticmethod
    def _process_next() -> bool:
        with SessionLocal() as db:
            next_id = db.query(Document.id).filter_by(status="QUEUED").order_by(Document.uploaded_at).limit(1).scalar()
            if not next_id:
                return False
            claimed = db.execute(update(Document).where(Document.id == next_id, Document.status == "QUEUED").values(
                status="PROCESSING", attempts=Document.attempts + 1)).rowcount
            db.commit()
            if not claimed:  # deleted in the meantime
                return True
            doc = db.get(Document, next_id)
            owner_id, filename = doc.owner_id, doc.filename
            try:
                IngestionService.process_document(db, doc)
                status, details = "SUCCESS", f"{doc.chunk_count} passage(s)"
            except ServiceError as e:
                status, details = "FAILED", e.message
            db.add(AuditLog(user_id=owner_id, action="DOCUMENT_INDEX", resource=f"Doc:{filename}", status=status, details=details))
            db.commit()
            return True
