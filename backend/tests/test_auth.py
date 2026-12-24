def test_health_check(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"

def test_login_with_json_and_form(client, make_user):
    user = make_user()
    for body in ({"json": {"email": user.email, "password": user.password}},
                 {"data": {"username": user.email, "password": user.password}}):
        res = client.post("/api/auth/login", **body)
        assert res.status_code == 200
        assert res.json()["user"]["email"] == user.email
        me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {res.json()['access_token']}"})
        assert me.json()["id"] == user.id

def test_create_admin_command(client, monkeypatch, capsys):
    from app import create_admin
    monkeypatch.setattr("sys.argv", ["create_admin", "First.Admin@plant.local"])
    monkeypatch.setattr("getpass.getpass", lambda prompt: "short")
    assert create_admin.main() == 1
    monkeypatch.setattr("getpass.getpass", lambda prompt: "First-Admin-Pass-1")
    assert create_admin.main() == 0
    assert create_admin.main() == 1  # never changes an existing account
    assert "First-Admin-Pass-1" not in "".join(capsys.readouterr())
    res = client.post("/api/auth/login", json={"email": "first.admin@plant.local", "password": "First-Admin-Pass-1"})
    assert res.status_code == 200 and res.json()["user"]["role"] == "ADMIN"
