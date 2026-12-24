"""Phase 5.2: only a manager's approval turns a recommendation into a work order."""
from concurrent.futures import ThreadPoolExecutor

import pytest


@pytest.fixture()
def recommend(client, make_user, machine):
    def do(account=None, **extra):
        body = {"machine_code": machine, "title": "Align the coupling", "description": "Laser alignment", "priority": "HIGH", **extra}
        return client.post("/api/recommendations", headers=(account or make_user()).headers, json=body)
    return do


def orders(client, account, machine):
    return client.get("/api/work-orders", headers=account.headers, params={"machine_code": machine}).json()


def test_recommendation_alone_creates_no_work_order(client, make_user, recommend, machine):
    res = recommend()
    assert res.status_code == 201 and res.json()["status"] == "PENDING"
    assert orders(client, make_user(), machine) == []


def test_only_managers_and_admins_decide(client, make_user, recommend, machine):
    rec = recommend().json()
    for role in ("ENGINEER", "INSPECTOR", "OPERATOR", "VIEWER"):
        for action in ("approve", "reject"):
            res = client.post(f"/api/recommendations/{rec['id']}/{action}", headers=make_user(role).headers, json={"note": "x"})
            assert res.status_code == 403
    assert orders(client, make_user(), machine) == []


def test_approval_creates_exactly_one_work_order(client, make_user, recommend, machine):
    rec, manager = recommend().json(), make_user("MANAGER")
    with ThreadPoolExecutor(4) as pool:
        codes = sorted(r.status_code for r in pool.map(
            lambda _: client.post(f"/api/recommendations/{rec['id']}/approve", headers=manager.headers, json={}), range(4)))
    assert codes == [200, 409, 409, 409]
    [order] = orders(client, manager, machine)
    assert order["title"] == "Align the coupling" and order["priority"] == "HIGH" and order["status"] == "OPEN"
    assert order["approved_by"] == manager.email and order["number"].startswith("WO-")
    [saved] = client.get("/api/recommendations", headers=manager.headers, params={"machine_code": machine}).json()
    assert saved["status"] == "APPROVED" and saved["decided_by"] == manager.email and saved["work_order"] == order["number"]


def test_rejection_needs_a_reason_and_is_final(client, make_user, recommend, machine):
    rec, manager = recommend().json(), make_user("MANAGER")
    url = f"/api/recommendations/{rec['id']}"
    assert client.post(f"{url}/reject", headers=manager.headers, json={"note": "  "}).status_code == 422
    assert client.post(f"{url}/reject", headers=manager.headers, json={"note": "Already done"}).status_code == 200
    assert client.post(f"{url}/approve", headers=manager.headers, json={}).status_code == 409
    assert orders(client, manager, machine) == []


def test_there_is_no_other_way_to_create_a_work_order(client, make_user):
    assert client.post("/api/work-orders", headers=make_user("ADMIN").headers, json={}).status_code == 405


def test_work_order_life_cycle(client, make_user, recommend, machine):
    manager, operator, viewer = make_user("MANAGER"), make_user("OPERATOR"), make_user("VIEWER")
    order = client.post(f"/api/recommendations/{recommend().json()['id']}/approve", headers=manager.headers, json={}).json()["work_order"]
    url = f"/api/work-orders/{order['id']}"
    put = lambda who, **body: client.put(url, headers=who.headers, json=body)
    assert put(viewer, status="IN_PROGRESS").status_code == 403
    assert put(operator, status="CANCELLED", note="no").status_code == 403
    assert put(operator, status="IN_PROGRESS").json()["status"] == "IN_PROGRESS"
    assert put(operator, status="DONE").status_code == 422  # what was done must be written down
    done = put(operator, status="DONE", note="Offset now 0.03 mm").json()
    assert done["status"] == "DONE" and done["completion_note"] == "Offset now 0.03 mm" and done["completed_at"]
    assert put(operator, status="OPEN").status_code == 409


def test_decisions_are_in_the_audit_log(client, make_user, recommend):
    rec, manager = recommend().json(), make_user("MANAGER")
    client.post(f"/api/recommendations/{rec['id']}/approve", headers=manager.headers, json={})
    logs = client.get("/api/audit-logs", headers=make_user("ADMIN").headers, params={"action": "RECOMMENDATION_APPROVED"}).json()
    assert rec["id"] in logs[0]["resource"] and logs[0]["user"] == manager.email
