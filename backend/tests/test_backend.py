def test_root_status(client):
    assert client.get("/").json()["status"] == "RUNNING"

def test_system_health_is_measured(client, make_user, model, monkeypatch):
    from app.core.config import settings
    headers = make_user().headers
    data = client.get("/api/system/health", headers=headers).json()
    assert data["status"] == "HEALTHY" and all(c["ok"] for c in data["checks"])
    monkeypatch.setattr(settings, "AI_BASE_URL", "http://127.0.0.1:9")
    data = client.get("/api/system/health", headers=headers).json()
    assert data["status"] == "DEGRADED"
    assert {c["name"]: c["ok"] for c in data["checks"]} == {
        "Database": True, "Search index": True, "Text model": False, "Vision model": False}

def test_no_response_claims_what_nobody_measured(client):
    response = client.get("/")
    claims = ("sovereign", "isolation", "cloud", "air-gap")
    assert not [h for h in response.headers if any(c in h.lower() for c in claims)]
    assert "data_sovereignty" not in response.json()

def test_model_choice_is_checked_and_survives_a_restart(client, make_user, model, monkeypatch):
    from app.core.config import settings
    from app.database.session import SessionLocal
    from app.services.app_settings import load_app_settings
    admin = make_user("ADMIN").headers
    monkeypatch.setattr(settings, "TEXT_MODEL", settings.TEXT_MODEL)
    model.models.append("other:latest")
    assert client.post("/api/models/configure", headers=admin, json={"text_model": "not-there"}).status_code == 422
    assert client.post("/api/models/configure", headers=admin, json={"text_model": "other:latest"}).json()["text_model"] == {
        "name": "other:latest", "installed": True}
    settings.TEXT_MODEL = "from-env"
    with SessionLocal() as db:
        load_app_settings(db)
        assert settings.TEXT_MODEL == "other:latest"
    client.post("/api/models/configure", headers=admin, json={"text_model": "test-text:latest"})

def test_security_page_counts_real_events(client, make_user):
    victim, admin = make_user(), make_user("ADMIN").headers
    before = client.get("/api/security/status", headers=admin).json()["failed_logins_24h"]
    for _ in range(5):
        client.post("/api/auth/login", json={"email": victim.email, "password": "wrong"})
    data = client.get("/api/security/status", headers=admin).json()
    assert data["failed_logins_24h"] == before + 5
    [account] = [a for a in data["accounts_with_failures"] if a["email"] == victim.email]
    assert account["failures"] == 5 and account["locked"] is True
    assert client.get("/api/security/status", headers=make_user().headers).status_code == 403
