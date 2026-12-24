import logging
from sqlalchemy.orm import Session
from app.database.models import Document, DocumentChunk, generate_uuid
from app.rag.parser import DocumentParser
from app.rag.chunker import TextChunker
from app.core.errors import ServiceError, UnavailableError
from app.rag.vector_store import vector_store
from app.services.embedding_service import BATCH_SIZE, EmbeddingService
from app.services.ocr_service import OCRUnavailableError

logger = logging.getLogger(__name__)

MAX_CHUNKS = 20_000

class IngestionError(ServiceError):
    """The file cannot be indexed as it is."""
    status_code = 422

class IngestionService:
    """The only ingestion pipeline: parse (with OCR) -> chunk -> embed -> index."""

    @classmethod
    def process_document(cls, db: Session, doc: Document) -> None:
        """Ingest a saved document. On failure, mark it FAILED with the reason and raise a ServiceError."""
        doc_id = doc.id
        doc.status = "PROCESSING"
        db.commit()

        try:
            cls._ingest(db, doc)
        except Exception as e:
            db.rollback()
            doc = db.get(Document, doc_id)
            error = e if isinstance(e, ServiceError) else IngestionError("The document could not be indexed because of a server error.")
            doc.status = "FAILED"
            doc.error = error.message
            doc.chunk_count = 0
            db.commit()
            logger.error(f"Ingestion failed for document {doc_id}: {e}", exc_info=True)
            try:
                vector_store.delete_document(doc_id)
            except UnavailableError as cleanup_error:
                logger.error(f"Vectors of {doc_id} could not be removed: {cleanup_error}")
            raise error from e

    @classmethod
    def _ingest(cls, db: Session, doc: Document) -> None:
        pages = cls._read_pages(doc)
        chunks = TextChunker().chunk_document_pages(pages, doc_id=doc.id, filename=doc.filename)
        if len(chunks) > MAX_CHUNKS:
            raise IngestionError("The document is too long. Split it into smaller files.")
        for chunk in chunks:
            chunk["id"] = generate_uuid()

        # Vectors first, because embedding can take minutes and an open database transaction would
        # block everyone else. Search ignores vectors whose passage is not in the database (yet).
        vector_store.delete_document(doc.id)
        for number, vectors in enumerate(EmbeddingService.embed_batches(c["content"] for c in chunks)):
            batch = chunks[number * BATCH_SIZE:(number + 1) * BATCH_SIZE]
            vector_store.add(doc.id, {chunk["id"]: vector for chunk, vector in zip(batch, vectors)})

        db.query(DocumentChunk).filter_by(document_id=doc.id).delete()  # from an earlier run
        db.add_all(DocumentChunk(
            id=chunk["id"],
            document_id=doc.id,
            chunk_index=chunk["chunk_index"],
            page_number=chunk["page_number"],
            section_title=chunk["section_title"][:255],
            content=chunk["content"]
        ) for chunk in chunks)
        doc.chunk_count = len(chunks)
        doc.status = "INDEXED"
        doc.error = None
        db.commit()

    @staticmethod
    def _read_pages(doc: Document) -> list:
        try:
            pages = DocumentParser.parse_file(doc.filepath, doc.filename)
        except OCRUnavailableError as e:
            raise UnavailableError(str(e)) from e
        except Exception as e:
            raise IngestionError(
                "The file could not be read. It may be damaged, password-protected, or not the type its name says."
            ) from e

        # PostgreSQL text columns reject NUL bytes
        for page in pages:
            page["content"] = page["content"].replace("\x00", "").strip()
        pages = [page for page in pages if page["content"]]
        if not pages:
            raise IngestionError("No readable text was found in this file.")
        return pages
