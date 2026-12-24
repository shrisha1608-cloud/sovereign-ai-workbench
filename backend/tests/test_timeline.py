"""Phase 5.3: one timeline per machine, without leaking documents or investigations."""


def test_timeline_joins_everything_in_order(client, make_user, upload, machine, model):
    from conftest import VISION
    engineer, manager = make_user(), make_user("MANAGER")
    h = engineer.headers
    doc = upload(engineer, f"{machine} must be aligned with a laser.", "guide.txt").json()
    upload(engineer, f"{machine}0 is another machine.", "other.txt")
    model.reply = lambda r: [VISION]
    client.post("/api/inspection/analyze", headers=h, data={"machine_code": machine},
                files={"file": ("p.png", __import__("test_security").PNG)})
    model.reply = lambda r: ['{"summary": "Misaligned", "hypotheses": [], "recommended_action": "Align", "missing_information": []}']
    client.post("/api/investigations/run", headers=h, json={"machine_code": machine, "issue": f"{machine} must be aligned?"})
    client.post("/api/data/upload", headers=h, data={"machine_code": machine}, files={"file": ("run.csv", b"t,temp\n1,70\n2,71\n")})
    rec = client.post("/api/recommendations", headers=h, json={"machine_code": machine, "title": "Align it", "description": "Laser"}).json()
    client.post(f"/api/recommendations/{rec['id']}/approve", headers=manager.headers, json={})

    events = client.get(f"/api/machines/{machine}/timeline", headers=h).json()
    assert [e["type"] for e in events] == ["WORK_ORDER", "RECOMMENDATION", "SENSOR_DATA", "INVESTIGATION", "INSPECTION", "DOCUMENT"]
    assert [e["time"] for e in events] == sorted((e["time"] for e in events), reverse=True)
    assert events[-1]["title"] == "guide.txt" and events[-1]["id"] == doc["id"]

    outsider = client.get(f"/api/machines/{machine}/timeline", headers=make_user(department="Quality").headers).json()
    assert {"DOCUMENT", "INVESTIGATION"}.isdisjoint(e["type"] for e in outsider) and len(outsider) == 4


def test_old_maintenance_records_are_placed_by_their_date(client, make_user, machine):
    from app.database.models import Machine, MaintenanceRecord
    from app.database.session import SessionLocal
    with SessionLocal() as db:
        m = db.query(Machine).filter_by(machine_code=machine).one()
        for date in ("2025-11-10", "spring 2024"):
            db.add(MaintenanceRecord(machine_id=m.id, date=date, technician="T", issue="Noise", action_taken="Oiled"))
        db.commit()
    first, second = client.get(f"/api/machines/{machine}/timeline", headers=make_user().headers).json()
    assert first["time"].startswith("2025-11-10") and second["time"] is None and "spring 2024" in second["title"]


def test_sensor_upload_checks_the_machine(client, make_user):
    res = client.post("/api/data/upload", headers=make_user().headers, data={"machine_code": "NOPE"}, files={"file": ("a.csv", b"a,b\n1,2\n")})
    assert res.status_code == 404
