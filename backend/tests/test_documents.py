def test_document_list(client, make_user, upload):
    user = make_user()
    doc = upload(user).json()
    res = client.get("/api/documents", headers=user.headers)
    assert res.status_code == 200
    assert doc["id"] in [d["id"] for d in res.json()]
