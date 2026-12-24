# Architecture

```
Browser -> Next.js (port 3000) -> FastAPI -> PostgreSQL or SQLite   records, passages, queue, audit log
                                          -> Qdrant                 one vector per passage
                                          -> Ollama, llama.cpp, vLLM
```
The browser talks only to Next.js, which passes `/api/*` on.

| Part | Where |
|---|---|
| Who may read which document | `backend/app/core/access.py` |
| Reading, splitting, embedding, indexing | `app/services/ingestion_service.py`, queue in `ingestion_worker.py` |
| Search | `app/rag/retrieval.py`: vector similarity plus shared words, then a minimum score |
| Model servers | `app/ai/providers.py` |
| Answers and refusals | `app/ai/chat.py`; citation check in `evidence.py` |
| Tools the model may use (read-only) | `app/ai/tools.py` |
| Approval and work orders | `app/api/work.py` |
| Baselines and anomalies | `app/services/anomaly.py`, `sensor_service.py` |
| Signed audit log | `app/services/audit_chain.py` |
| Schema changes | `backend/alembic/versions`, applied at every start |

## Decisions worth knowing
- The database decides what may be retrieved. Qdrant only stores vectors, so deleting or reclassifying a document takes effect at once.
- Models never write anything. Their suggestions reach the plant only through a person.
- Document text is untrusted. It is escaped and numbered in the prompt, and no instruction in it can call a tool that changes something, because there is none.
- Run one backend process. The ingestion queue recovers after a restart on that assumption, and the Qdrant folder mode allows only one process anyway.
