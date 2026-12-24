"""Point every test at a throwaway database and upload folder.

This must run before anything imports app.core.config, which reads the
environment once at import time.
"""
import json
import os
import secrets
import tempfile
import time
import uuid

import pytest

_tmp = tempfile.mkdtemp(prefix="sovereign-tests-")
os.environ["DATABASE_URL"] = os.environ.get("TEST_DATABASE_URL") or f"sqlite:///{_tmp}/test.db"  # an empty database
os.environ["STORAGE_PATH"] = os.path.join(_tmp, "uploads")
os.environ["DEMO_DATA_PATH"] = os.path.join(_tmp, "demo")
os.environ["JWT_SECRET"] = secrets.token_hex(32)
os.environ["DEMO_MODE"] = "false"
os.environ["QDRANT_URL"] = os.environ.get("TEST_QDRANT_URL", "")
os.environ["QDRANT_PATH"] = os.path.join(_tmp, "qdrant")
os.environ["ALLOW_EXTERNAL_APIS"] = "false"

from fake_model_server import FakeModelServer  # noqa: E402

_model_server = FakeModelServer()
os.environ["AI_PROVIDER"] = "ollama"
os.environ["AI_BASE_URL"] = _model_server.url
os.environ["TEXT_MODEL"] = "test-text:latest"
os.environ["VISION_MODEL"] = "test-vision:latest"

PASSWORD = "Correct-Horse-Battery-9"


class Account:
    def __init__(self, id, email, token):
        self.id = id
        self.email = email
        self.password = PASSWORD
        self.headers = {"Authorization": f"Bearer {token}"}


def wait_for_indexing(client, headers, res):
    if res.status_code != 202:
        return res
    for _ in range(1200):
        doc = client.get(f"/api/documents/{res.json()['id']}", headers=headers)
        if doc.json()["status"] in ("INDEXED", "FAILED"):
            return doc
        time.sleep(0.05)
    raise AssertionError("The document was not indexed within a minute")


@pytest.fixture()
def model():
    """The fake model server, reset for each test."""
    _model_server.reset()
    yield _model_server
    _model_server.reset()


@pytest.fixture(scope="session")
def client():
    from fastapi.testclient import TestClient
    from app.main import app
    with TestClient(app, raise_server_exceptions=False) as c:  # runs start-up and shutdown
        yield c


@pytest.fixture(scope="session")
def make_user(client):
    """Create an active account directly in the database and sign it in."""
    from app.core.security import create_access_token, get_password_hash
    from app.database.models import User
    from app.database.session import SessionLocal

    hashed = get_password_hash(PASSWORD)

    def make(role="ENGINEER", department="Operations", is_active=True):
        db = SessionLocal()
        try:
            user = User(email=f"{uuid.uuid4().hex}@plant.local", hashed_password=hashed,
                        full_name="Test User", role=role, department=department, is_active=is_active)
            db.add(user)
            db.commit()
            token = create_access_token({"sub": user.email, "user_id": user.id, "role": role, "department": department})
            return Account(user.id, user.email, token)
        finally:
            db.close()

    return make


@pytest.fixture()
def ask(client):
    """Ask through the streaming endpoint. Returns (final event, all events)."""
    def do(account, query, **body):
        res = client.post("/api/chat/stream", headers=account.headers, json={"query": query, **body})
        assert res.status_code == 200, res.text
        events = [json.loads(line[6:]) for line in res.text.splitlines() if line.startswith("data: ")]
        return events[-1], events
    return do


@pytest.fixture()
def upload(client):
    """Upload a file as a user. Once accepted, wait and return the document as it ends up."""
    def do(account, text="Bearing limit is 85 C.", name="note.txt", **form):
        res = client.post("/api/documents/upload", headers=account.headers, data=form,
                           files={"file": (name, text.encode() if isinstance(text, str) else text)})
        return wait_for_indexing(client, account.headers, res)
    return do


VISION = ('{"component": "roller bearing", "visible_condition": "orange deposits on the outer ring", "image_quality": "CLEAR",'
          ' "findings": [{"description": "corrosion", "severity": "WARNING"}], "recommended_action": "Clean and re-inspect"}')


@pytest.fixture()
def machine(client, make_user):
    code = f"M-{uuid.uuid4().hex[:8].upper()}"
    res = client.post("/api/machines", headers=make_user().headers,
                      json={"machine_code": code, "name": "Test pump", "category": "Pump", "location": "Hall 1"})
    assert res.status_code == 201, res.text
    return code
