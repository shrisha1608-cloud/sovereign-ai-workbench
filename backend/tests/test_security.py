"""Phase 2: each test performs an attack and checks that the server refuses it."""
import io
import os
import subprocess
import sys
import uuid
import zipfile

import pytest

from app.core.config import settings
from app.database.models import Document, User
from app.database.session import SessionLocal
from conftest import VISION

BACKEND = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OLD_PUBLIC_SECRET = "sovereign_secret_key_sih_2026_industrial_workbench_987654321"


def register(client, email=None, **extra):
    body = {"email": email or f"{uuid.uuid4().hex}@plant.local", "password": "A-Long-Password-1",
            "full_name": "New Person", "department": "Operations", **extra}
    return client.post("/api/auth/register", json=body)


def login(client, email, password):
    return client.post("/api/auth/login", json={"email": email, "password": password})


# --- Registration and login -------------------------------------------------

def test_registering_an_existing_email_gives_no_token(client, make_user):
    victim = make_user("ADMIN")
    for email in (victim.email, victim.email.upper()):
        res = register(client, email)
        assert res.status_code == 403
        assert "access_token" not in res.text


def test_nobody_can_choose_their_own_role(client):
    assert register(client, role="ADMIN").status_code == 403


def test_new_account_cannot_sign_in_until_an_admin_approves_it(client, make_user):
    email = f"{uuid.uuid4().hex}@plant.local"
    res = register(client, email, department="Power Generation")
    assert res.status_code == 202
    assert "access_token" not in res.text
    assert login(client, email, "A-Long-Password-1").status_code == 403

    admin = make_user("ADMIN")
    pending = [u for u in client.get("/api/users", headers=admin.headers).json() if u["email"] == email][0]
    assert pending["is_active"] is False and pending["role"] == "VIEWER"
    res = client.put(f"/api/users/{pending['id']}", headers=admin.headers,
                     json={"is_active": True, "role": "ENGINEER"})
    assert res.status_code == 200
    assert login(client, email, "A-Long-Password-1").status_code == 200


def test_short_password_is_rejected(client):
    assert register(client, password="short").status_code == 422


@pytest.mark.parametrize("email", [
    "admin@sovereignaiworkbench.local", "engineer@sovereignaiworkbench.local", "engineer@sovereign.local",
    "inspector@sovereignaiworkbench.local", "test_engineer@sovereign.local",
])
def test_demo_logins_are_gone(client, email):
    assert login(client, email, "anything").status_code == 401
    db = SessionLocal()
    try:
        assert db.query(User).filter_by(email=email).count() == 0
    finally:
        db.close()


def test_wrong_password_is_401(client, make_user):
    assert login(client, make_user().email, "wrong").status_code == 401


def test_login_is_rate_limited_per_account(client, make_user):
    target, bystander = make_user(), make_user()
    codes = [login(client, target.email, f"guess-{i}").status_code for i in range(7)]
    assert codes == [401] * 5 + [429] * 2
    blocked = login(client, target.email.upper(), target.password)
    assert blocked.status_code == 429 and int(blocked.headers["retry-after"]) > 0
    assert login(client, bystander.email, bystander.password).status_code == 200


def test_successful_login_clears_earlier_typos(client, make_user):
    user = make_user()
    for _ in range(2):
        for i in range(4):
            assert login(client, user.email, "typo").status_code == 401
        assert login(client, user.email, user.password).status_code == 200


def test_malformed_login_body_is_not_a_server_error(client):
    for body in (b"not json", b"[]", b'{"email": 5, "password": {}}'):
        res = client.post("/api/auth/login", content=body, headers={"content-type": "application/json"})
        assert res.status_code == 400


# --- Tokens -----------------------------------------------------------------

@pytest.mark.parametrize("secret", [None, "", "short", OLD_PUBLIC_SECRET])
def test_server_refuses_to_start_without_a_strong_secret(secret, tmp_path):
    env = {k: v for k, v in os.environ.items() if k != "JWT_SECRET"}
    if secret is not None:
        env["JWT_SECRET"] = secret
    env["PYTHONPATH"] = BACKEND
    out = subprocess.run([sys.executable, "-c", "import app.main"], env=env, cwd=tmp_path,
                         capture_output=True, text=True, timeout=120)
    assert out.returncode != 0
    assert "JWT_SECRET" in out.stderr
    if secret:
        assert secret not in out.stderr


def test_token_forged_with_the_old_public_secret_is_401(client, make_user):
    import jwt
    admin = make_user("ADMIN")
    forged = jwt.encode({"user_id": admin.id, "sub": admin.email, "role": "ADMIN", "exp": 4102444800},
                        OLD_PUBLIC_SECRET, algorithm="HS256")
    assert client.get("/api/users", headers={"Authorization": f"Bearer {forged}"}).status_code == 401


@pytest.mark.parametrize("token", ["demo-token", "local_demo_session_1"])
def test_fake_frontend_tokens_are_401(client, token):
    assert client.get("/api/documents", headers={"Authorization": f"Bearer {token}"}).status_code == 401


def test_deactivated_user_loses_access_immediately(client, make_user):
    admin, user = make_user("ADMIN"), make_user()
    assert client.get("/api/documents", headers=user.headers).status_code == 200
    client.delete(f"/api/users/{user.id}", headers=admin.headers)
    assert client.get("/api/documents", headers=user.headers).status_code == 401
    assert login(client, user.email, user.password).status_code == 403


def test_demoted_admin_loses_admin_rights_immediately(client, make_user):
    admin, other = make_user("ADMIN"), make_user("ADMIN")
    client.put(f"/api/users/{other.id}", headers=admin.headers, json={"role": "VIEWER"})
    assert client.get("/api/audit-logs", headers=other.headers).status_code == 403


# --- Every route needs a login ----------------------------------------------

PUBLIC = {("GET", "/"), ("GET", "/health"), ("POST", "/api/auth/login"), ("POST", "/api/auth/register")}


def test_every_other_route_requires_login(client):
    from app.main import app
    open_routes = []
    checked = 0
    for path, methods in app.openapi()["paths"].items():
        for method in methods:
            if (method.upper(), path) in PUBLIC:
                continue
            checked += 1
            url = path.replace("{", "").replace("}", "")
            if client.request(method.upper(), url).status_code != 401:
                open_routes.append(f"{method.upper()} {path}")
    assert checked > 30
    assert open_routes == []


def test_uploads_are_not_served_without_login(client, make_user, upload):
    owner = make_user()
    doc_id = upload(owner, "private").json()["id"]
    db = SessionLocal()
    stored = os.path.basename(db.get(Document, doc_id).filepath)
    db.close()
    assert client.get(f"/files/{stored}").status_code == 404  # the public mount no longer exists
    assert client.get(f"/api/documents/{doc_id}/file").status_code == 401
    assert client.get(f"/api/documents/{doc_id}/file", headers=make_user(department="Other").headers).status_code == 403
    ok = client.get(f"/api/documents/{doc_id}/file", headers=owner.headers)
    assert ok.status_code == 200 and ok.content == b"private"
    assert ok.headers["content-disposition"].startswith("attachment")


# --- Documents --------------------------------------------------------------

READ_PATHS = ["", "/status", "/metadata", "/chunks", "/file"]


def readable(client, account, doc_id):
    codes = {client.get(f"/api/documents/{doc_id}{p}", headers=account.headers).status_code for p in READ_PATHS}
    assert len(codes) == 1, codes
    listed = doc_id in [d["id"] for d in client.get("/api/documents", headers=account.headers).json()]
    assert listed == (codes == {200})
    return codes.pop()


@pytest.mark.parametrize("classification,role,department,expected", [
    ("CONFIDENTIAL", "ENGINEER", "Operations", 200),
    ("CONFIDENTIAL", "INSPECTOR", "Operations", 403),
    ("CONFIDENTIAL", "VIEWER", "Operations", 403),
    ("CONFIDENTIAL", "ENGINEER", "Quality", 403),
    ("CONFIDENTIAL", "ADMIN", "Quality", 200),
    ("CONFIDENTIAL", "MADE_UP_ROLE", "Operations", 403),
    ("RESTRICTED", "INSPECTOR", "Operations", 200),
    ("RESTRICTED", "VIEWER", "Operations", 403),
    ("INTERNAL", "VIEWER", "Operations", 200),
    ("INTERNAL", "VIEWER", "Quality", 403),
    ("PUBLIC", "VIEWER", "Quality", 200),
])
def test_document_access_matrix(client, make_user, upload, classification, role, department, expected):
    owner = make_user()
    doc_id = upload(owner, security_classification=classification).json()["id"]
    assert readable(client, make_user(role, department), doc_id) == expected
    assert readable(client, owner, doc_id) == 200


def test_only_owner_or_admin_can_delete(client, make_user, upload):
    owner = make_user()
    doc_id = upload(owner).json()["id"]
    colleague = make_user()
    assert client.get(f"/api/documents/{doc_id}", headers=colleague.headers).status_code == 200
    assert client.delete(f"/api/documents/{doc_id}", headers=colleague.headers).status_code == 403
    assert client.delete(f"/api/documents/{doc_id}", headers=owner.headers).status_code == 200
    second = upload(owner).json()["id"]
    assert client.delete(f"/api/documents/{second}", headers=make_user("ADMIN").headers).status_code == 200


def test_upload_rules(make_user, upload):
    assert upload(make_user("VIEWER")).status_code == 403
    assert upload(make_user(), department="Quality").status_code == 403
    assert upload(make_user("ADMIN"), department="Quality").json()["department"] == "Quality"
    assert upload(make_user(department="Quality")).json()["department"] == "Quality"
    assert upload(make_user(), security_classification="ANYTHING").status_code == 422


# --- Retrieval: search, chat, streaming, agents -------------------------------

@pytest.fixture()
def secret_doc(make_user, upload):
    owner = make_user()
    word = f"secretword{uuid.uuid4().hex}"
    name = f"{word}.txt"
    doc = upload(owner, " ".join([word] * 60), name).json()
    return owner, word, name, doc["id"]


def test_search_hides_other_departments(client, make_user, secret_doc):
    owner, word, name, _ = secret_doc
    outsider = make_user(department="Quality")
    query = " ".join([word] * 60)  # same text, so it ranks first for anyone allowed to see it
    assert name in client.get("/api/search", params={"q": query}, headers=owner.headers).text
    for department in (None, "Operations", "ALL"):
        params = {"q": query, **({"department": department} if department else {})}
        res = client.get("/api/search", params=params, headers=outsider.headers)
        assert res.status_code == 200
        assert name not in res.text


def test_chat_and_stream_hide_other_departments(client, make_user, secret_doc, ask, model):
    owner, word, name, _ = secret_doc
    outsider = make_user(department="Quality")
    query = " ".join([word] * 60)

    chat = client.post("/api/chat/query", json={"query": query}, headers=owner.headers).json()
    assert [c["filename"] for c in chat["citations"]] == [name]
    assert [c["filename"] for c in ask(owner, query)[0]["citations"]] == [name]

    model.requests.clear()
    chat = client.post("/api/chat/query", json={"query": query}, headers=outsider.headers)
    assert chat.status_code == 200 and name not in chat.text
    done, events = ask(outsider, query)
    assert done["type"] == "done" and name not in str(events)
    assert name not in str(model.requests)  # not even shown to the model


def test_deleted_document_is_no_longer_retrieved(client, secret_doc):
    owner, word, name, doc_id = secret_doc
    client.delete(f"/api/documents/{doc_id}", headers=owner.headers)
    assert name not in client.get("/api/search", params={"q": " ".join([word] * 60)}, headers=owner.headers).text


def test_conversations_are_private(client, make_user):
    owner, other = make_user(), make_user()
    conv = client.post("/api/chat/query", json={"query": "private question"}, headers=owner.headers).json()["conversation_id"]
    for intruder in (other, make_user("ADMIN")):
        assert client.get(f"/api/chat/conversations/{conv}", headers=intruder.headers).status_code == 403
        assert client.post("/api/chat/query", json={"query": "x", "conversation_id": conv},
                           headers=intruder.headers).status_code == 403
    assert client.get(f"/api/chat/conversations/{conv}", headers=owner.headers).status_code == 200


def test_chat_attachments_cannot_read_server_files(client, make_user, tmp_path):
    user = make_user()
    secret = tmp_path / "secret.csv"
    secret.write_text("temperature\n4242\n")
    for value in (str(secret), "../../../etc/passwd", "/etc/passwd"):
        for path in ("query", "stream"):
            res = client.post(f"/api/chat/{path}", json={"query": "x", "document_ids": [value]}, headers=user.headers)
            assert res.status_code == 403
            assert "4242" not in res.text


def test_chat_attachment_must_be_readable_by_the_user(client, make_user, upload, model):
    owner = make_user()
    doc_id = upload(owner, "t,temperature\n1,99\n2,98\n", "sensor.csv").json()["id"]
    body = {"query": "check", "document_ids": [doc_id]}
    ok = client.post("/api/chat/query", json=body, headers=owner.headers)
    assert ok.status_code == 200 and ok.json()["citations"][0]["document_id"] == doc_id
    assert "1,99" in model.requests[-1]["messages"][-1]["content"]
    assert client.post("/api/chat/query", json=body, headers=make_user(department="Quality").headers).status_code == 403


# --- Admin-only actions -------------------------------------------------------

def test_admin_actions_are_403_for_everyone_else(client, make_user):
    victim = make_user()
    for role in ("ENGINEER", "VIEWER", "NOT_ADMIN"):
        h = make_user(role).headers
        assert client.get("/api/audit-logs", headers=h).status_code == 403
        assert client.get(f"/api/users/{victim.id}", headers=h).status_code == 403
        assert client.put(f"/api/users/{victim.id}", headers=h, json={"role": "ADMIN"}).status_code == 403
        assert client.get("/api/settings", headers=h).status_code == 403
        assert client.post("/api/models/configure", headers=h, json={
            "text_model": "evil", "vision_model": "evil"}).status_code == 403
    assert settings.TEXT_MODEL != "evil"


def test_admin_cannot_lock_themselves_out(client, make_user):
    admin = make_user("ADMIN")
    assert client.put(f"/api/users/{admin.id}", headers=admin.headers, json={"role": "VIEWER"}).status_code == 403
    assert client.delete(f"/api/users/{admin.id}", headers=admin.headers).status_code == 403


def test_unknown_role_is_rejected(client, make_user):
    res = client.put(f"/api/users/{make_user().id}", headers=make_user("ADMIN").headers, json={"role": "SUPERADMIN"})
    assert res.status_code == 422


def test_dashboard_does_not_leak_other_peoples_activity(client, make_user, secret_doc):
    _, _, name, _ = secret_doc
    assert name not in client.get("/api/dashboard/overview", headers=make_user(department="Quality").headers).text


def test_demo_seed_needs_demo_mode_and_admin(client, make_user, monkeypatch):
    admin = make_user("ADMIN")
    assert client.post("/api/demo/seed").status_code == 401
    assert client.post("/api/demo/seed", headers=admin.headers).status_code == 403
    monkeypatch.setattr(settings, "DEMO_MODE", True, raising=False)
    assert client.post("/api/demo/seed", headers=make_user().headers).status_code == 403
    db = SessionLocal()
    before = db.query(User).count()
    res = client.post("/api/demo/seed", headers=admin.headers)
    assert res.status_code == 200
    assert db.query(User).count() == before  # no accounts with known passwords
    assert "password" not in res.text.lower()
    db.close()


# --- Uploads ------------------------------------------------------------------

def _png():
    from PIL import Image
    buf = io.BytesIO()
    Image.new("RGB", (8, 8)).save(buf, "PNG")
    return buf.getvalue()


PNG = _png()
CSV = b"t,temperature\n1,70\n2,71\n"
ENDPOINTS = [("/api/data/upload", "csv", CSV), ("/api/inspection/analyze", "png", PNG), ("/api/documents/upload", "txt", b"hello")]


@pytest.fixture()
def form(machine, model):
    """What the inspection endpoint needs besides the file. The other endpoints ignore it."""
    model.reply = lambda r: [VISION]
    return {"machine_code": machine}


def snapshot():
    root = os.path.dirname(settings.STORAGE_PATH)
    return {os.path.join(d, f): open(os.path.join(d, f), "rb").read() for d, _, files in os.walk(root)
            for f in files if not f.startswith("test.db") and "qdrant" not in d}


@pytest.mark.parametrize("url,ext,data", ENDPOINTS)
@pytest.mark.parametrize("prefix", ["../", "../../", "..\\", "/tmp/", "sub/../../"])
def test_upload_name_cannot_escape_the_upload_folder(client, make_user, form, url, ext, data, prefix):
    name = f"escaped-{uuid.uuid4().hex}.{ext}"
    before = snapshot()
    client.post(url, headers=make_user().headers, data=form, files={"file": (prefix + name, data)})
    assert not os.path.exists(f"/tmp/{name}")
    new = set(snapshot()) - set(before)
    assert len(new) == 1
    assert os.path.dirname(new.pop()) == settings.STORAGE_PATH


@pytest.mark.parametrize("url,ext,data", ENDPOINTS)
def test_same_name_upload_does_not_overwrite(client, make_user, form, url, ext, data):
    name = f"same.{ext}"
    for i in range(2):
        before = snapshot()
        res = client.post(url, headers=make_user().headers, data=form, files={"file": (name, data + b"\n" * i)})
        assert res.status_code in (200, 202), res.text
        assert res.json()["filename"] == name
        after = snapshot()
        assert {k: after[k] for k in before} == before
        assert len(after) == len(before) + 1


@pytest.mark.parametrize("url,name,data", [
    ("/api/documents/upload", "a.pdf", b"MZ\x90\0 program"),
    ("/api/documents/upload", "a.docx", b"plain text"),
    ("/api/documents/upload", "a.png", b"%PDF-1.7"),
    ("/api/documents/upload", "a.txt", b"\x7fELF" + b"\0" * 200),
    ("/api/data/upload", "a.csv", b"%PDF-1.7 not a csv"),
    ("/api/inspection/analyze", "a.png", b"<svg onload=alert(1)>"),
    ("/api/inspection/analyze", "a.svg", b"<svg/>"),
    ("/api/data/upload", "a.exe", b"MZ"),
])
def test_content_must_match_the_file_type(client, make_user, form, url, name, data):
    before = snapshot()
    res = client.post(url, headers=make_user().headers, data=form, files={"file": (name, data)})
    assert res.status_code in (400, 415), res.text
    assert snapshot() == before


def test_xlsx_renamed_to_docx_and_zip_bomb_are_rejected(client, make_user):
    def make_zip(member, size=10):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr(member, b"0" * size)
        return buf.getvalue()

    h = make_user().headers
    send = lambda name, data: client.post("/api/documents/upload", headers=h, files={"file": (name, data)}).status_code
    assert send("a.docx", make_zip("xl/workbook.xml")) == 415
    assert send("a.docx", make_zip("word/document.xml", 300_000_000)) == 413


@pytest.mark.parametrize("url,ext,data", ENDPOINTS)
def test_oversized_upload_is_413(client, make_user, form, monkeypatch, url, ext, data):
    monkeypatch.setattr(settings, "MAX_UPLOAD_MB", 1, raising=False)
    h, before = make_user().headers, snapshot()
    for size in (1_100_000, 4_000_000):
        assert client.post(url, headers=h, data=form, files={"file": (f"big.{ext}", data + b"1\n" * (size // 2))}).status_code == 413
    assert snapshot() == before


def test_body_without_a_length_is_refused(client, make_user):
    res = client.post("/api/documents/upload", headers=make_user().headers, content=iter([b"x"] * 3))
    assert res.status_code == 411


@pytest.mark.parametrize("url,ext,data", ENDPOINTS[:2])
def test_viewer_cannot_upload(client, make_user, form, url, ext, data):
    assert client.post(url, headers=make_user("VIEWER").headers, data=form, files={"file": (f"a.{ext}", data)}).status_code == 403


# --- CORS -----------------------------------------------------------------------

def test_cors_allows_only_configured_origins(client):
    def allowed(origin):
        res = client.options("/api/documents", headers={"Origin": origin, "Access-Control-Request-Method": "GET"})
        return res.headers.get("access-control-allow-origin")
    assert allowed("https://evil.example") is None
    assert allowed("http://localhost:3000") == "http://localhost:3000"


def test_firebase_is_gone(client):
    out = subprocess.run([sys.executable, "-c", "import app.main, sys; print('firebase_admin' in sys.modules)"],
                         cwd=BACKEND, capture_output=True, text=True, timeout=120)
    assert out.stdout.strip() == "False", out.stderr[-500:]
