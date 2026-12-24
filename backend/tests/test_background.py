"""Phase 5.6: uploads return at once and are indexed by a worker that survives a restart."""
import time

from app.database.models import Document
from app.database.session import SessionLocal
from app.services.ingestion_worker import MAX_ATTEMPTS, IngestionWorker


def send(client, user, text="Relief valve opens at 40 bar."):
    return client.post("/api/documents/upload", headers=user.headers, files={"file": ("a.txt", text.encode())})


def final(client, user, doc_id):
    for _ in range(200):
        doc = client.get(f"/api/documents/{doc_id}", headers=user.headers).json()
        if doc["status"] in ("INDEXED", "FAILED"):
            return doc
        time.sleep(0.05)
    raise AssertionError(f"still {doc['status']}")


def test_upload_answers_before_indexing(client, make_user, monkeypatch):
    from app.services.ingestion_service import IngestionService
    real = IngestionService._ingest.__func__
    monkeypatch.setattr(IngestionService, "_ingest", classmethod(lambda cls, db, doc: (time.sleep(0.5), real(cls, db, doc))))
    user, started = make_user(), time.time()
    res = send(client, user)
    assert res.status_code == 202 and res.json()["status"] == "QUEUED" and time.time() - started < 0.4
    busy = client.delete(f"/api/documents/{res.json()['id']}", headers=user.headers).status_code
    assert busy in (200, 409)
    if busy == 409:
        assert final(client, user, res.json()["id"])["status"] == "INDEXED"


def test_work_interrupted_by_a_restart_is_done_again(client, make_user):
    user = make_user()
    doc_id = send(client, user).json()["id"]
    final(client, user, doc_id)
    with SessionLocal() as db:
        db.get(Document, doc_id).status = "PROCESSING"  # as a crash would leave it
        db.commit()
    IngestionWorker.recover()
    client.app.state.worker.notify()
    doc = final(client, user, doc_id)
    assert doc["status"] == "INDEXED" and doc["chunk_count"] == 1
    assert len(client.get(f"/api/documents/{doc_id}/chunks", headers=user.headers).json()) == 1  # not twice


def test_a_file_that_keeps_crashing_the_server_is_given_up(client, make_user):
    user = make_user()
    doc_id = send(client, user).json()["id"]
    final(client, user, doc_id)
    with SessionLocal() as db:
        doc = db.get(Document, doc_id)
        doc.status, doc.attempts = "PROCESSING", MAX_ATTEMPTS
        db.commit()
    IngestionWorker.recover()
    assert final(client, user, doc_id)["status"] == "FAILED"


def test_retry_after_a_failure(client, make_user, monkeypatch):
    from app.core.errors import UnavailableError
    from app.rag.vector_store import vector_store

    def down(*args):
        raise UnavailableError("The search index is not reachable.")
    user = make_user()
    with monkeypatch.context() as m:
        m.setattr(vector_store, "add", down)
        doc_id = send(client, user).json()["id"]
        doc = final(client, user, doc_id)
    assert doc["status"] == "FAILED" and "not reachable" in doc["error"]
    assert client.post(f"/api/documents/{doc_id}/retry", headers=make_user().headers).status_code == 403
    assert client.post(f"/api/documents/{doc_id}/retry", headers=user.headers).status_code == 202
    doc = final(client, user, doc_id)
    assert doc["status"] == "INDEXED" and doc["error"] is None
    assert client.post(f"/api/documents/{doc_id}/retry", headers=user.headers).status_code == 409
