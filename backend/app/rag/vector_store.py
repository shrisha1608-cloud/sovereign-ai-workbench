"""Document vectors in Qdrant: a server when QDRANT_URL is set, otherwise a local folder."""
import logging
import threading
from contextlib import contextmanager
from typing import Dict, Iterable, List, Tuple

import httpx
from qdrant_client import QdrantClient, models
from qdrant_client.http.exceptions import ApiException

from app.core.config import settings
from app.core.errors import UnavailableError
from app.core.network import require_local
from app.services.embedding_service import DIMENSIONS

logger = logging.getLogger(__name__)

COLLECTION = "document_chunks_minilm_v1"

class VectorStore:
    """Holds one vector per DocumentChunk, under the chunk's own id.

    The payload is only the document id. Text, file names and access rules stay
    in the database, so they can never disagree with a copy in here.
    """

    def __init__(self):
        self._client = None
        self._lock = threading.RLock()  # the folder mode is not safe for concurrent use

    @contextmanager
    def _open(self):
        with self._lock:
            try:
                if self._client is None:
                    self._client = self._connect()
                yield self._client
            except (ApiException, httpx.HTTPError, OSError, RuntimeError) as e:
                logger.error(f"Vector store error: {e}")
                self.close()
                raise UnavailableError("The search index is not reachable. Check that Qdrant is running.") from e

    def _connect(self) -> QdrantClient:
        if settings.QDRANT_URL:
            require_local(settings.QDRANT_URL, "QDRANT_URL")
            client = QdrantClient(url=settings.QDRANT_URL, timeout=30, check_compatibility=False, trust_env=False)
        else:
            client = QdrantClient(path=settings.QDRANT_PATH, force_disable_check_same_thread=True)
        if not client.collection_exists(COLLECTION):
            client.create_collection(COLLECTION, vectors_config=models.VectorParams(
                size=DIMENSIONS, distance=models.Distance.COSINE))
            if settings.QDRANT_URL:
                client.create_payload_index(COLLECTION, "document_id", models.PayloadSchemaType.KEYWORD)
        return client

    def close(self) -> None:
        with self._lock:
            client, self._client = self._client, None
            if client:
                client.close()

    @staticmethod
    def _of(document_ids: Iterable[str]) -> models.Filter:
        return models.Filter(must=[models.FieldCondition(
            key="document_id", match=models.MatchAny(any=list(document_ids)))])

    def add(self, document_id: str, vectors: Dict[str, List[float]]) -> None:
        """Store {chunk id: vector}."""
        with self._open() as client:
            client.upsert(COLLECTION, wait=True, points=[
                models.PointStruct(id=chunk_id, vector=vector, payload={"document_id": document_id})
                for chunk_id, vector in vectors.items()])

    def delete_document(self, document_id: str) -> None:
        with self._open() as client:
            client.delete(COLLECTION, points_selector=models.FilterSelector(filter=self._of([document_id])), wait=True)

    def search(self, vector: List[float], allowed_document_ids: Iterable[str], limit: int) -> List[Tuple[str, float]]:
        """Return (chunk id, cosine similarity), best first, from the allowed documents only."""
        allowed = list(allowed_document_ids)
        if not allowed:
            return []
        with self._open() as client:
            result = client.query_points(COLLECTION, query=vector, query_filter=self._of(allowed), limit=limit)
            return [(str(p.id), p.score) for p in result.points]

    def count(self, document_id: str | None = None) -> int:
        with self._open() as client:
            return client.count(COLLECTION, count_filter=self._of([document_id]) if document_id else None).count

vector_store = VectorStore()
