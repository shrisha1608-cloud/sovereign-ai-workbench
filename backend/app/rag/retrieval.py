"""Finds the passages a user may read that best match a question."""
import re
from dataclasses import dataclass
from typing import List, Optional, Set

from sqlalchemy.orm import Session

from app.core.access import readable_document_ids
from app.database.models import Document, DocumentChunk
from app.rag.vector_store import vector_store
from app.services.embedding_service import EmbeddingService

KEYWORD_WEIGHT = 0.25
_STOP_WORDS = set("a an and any are as at be by can do does for from has have how i if in is it its me must of on or "
                  "our should than that the their there this to was what when where which who why will with you your".split())

@dataclass
class Passage:
    chunk_id: str
    document_id: str
    filename: str
    department: str
    security_classification: str
    page: int
    section: str
    content: str
    score: float  # cosine similarity plus up to KEYWORD_WEIGHT for shared words

def content_words(text: str) -> Set[str]:
    """Words and codes such as PUMP-7, without a plural s."""
    found = re.findall(r"[a-z0-9]+(?:[-./][a-z0-9]+)*", text.lower())
    return {w[:-1] if len(w) > 3 and w.endswith("s") else w for w in found} - _STOP_WORDS

def search_passages(db: Session, user: dict, query: str, top_k: int = 5, department: Optional[str] = None,
                    document_ids: Optional[Set[str]] = None) -> List[Passage]:
    """`department` and `document_ids` can only narrow what the user may already read."""
    allowed = readable_document_ids(db, user, department)
    if document_ids is not None:
        allowed &= document_ids
    hits = dict(vector_store.search(EmbeddingService.embed_text(query), allowed, limit=max(40, top_k * 4)))
    if not hits:
        return []

    query_words = content_words(query)
    rows = db.query(DocumentChunk, Document).join(Document, DocumentChunk.document_id == Document.id).filter(
        DocumentChunk.id.in_(list(hits)), Document.id.in_(allowed))
    passages, seen = [], set()
    for chunk, doc in rows:
        shared = len(query_words & content_words(chunk.content)) / len(query_words) if query_words else 0
        passages.append(Passage(chunk.id, doc.id, doc.filename, doc.department, doc.security_classification,
                                chunk.page_number, chunk.section_title or "", chunk.content,
                                round(hits[chunk.id] + KEYWORD_WEIGHT * shared, 4)))
    passages.sort(key=lambda p: p.score, reverse=True)
    unique = [p for p in passages if not (p.content in seen or seen.add(p.content))]
    return unique[:top_k]
