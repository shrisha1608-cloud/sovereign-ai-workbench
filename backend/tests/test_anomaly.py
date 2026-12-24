"""Phase 5.5: anomalies are judged against a machine's own baseline, not fixed limits."""
import numpy as np

from app.services.anomaly import find_anomalies, make_baseline
from evals.anomaly import TEST_SEEDS, score


def test_detector_on_held_out_labelled_data():
    result = score(TEST_SEEDS)
    assert result["faults"] == 300
    assert result["recall"] >= 0.95 and result["precision"] >= 0.95
    assert result["clean recordings with a false alarm"] <= 5


def test_edge_cases():
    flat = make_baseline(np.full(100, 3600.0))
    assert find_anomalies(np.array([3600.0, 3601, 3599] * 20), flat) == []
    assert find_anomalies(np.full(50, 3000.0), flat)[0].score < 0
    assert make_baseline(np.arange(10.0)) is None
    assert find_anomalies(np.array([np.nan, np.nan]), flat) == []
    gap = np.concatenate([np.full(40, 3600.0), [np.nan] * 5, np.full(10, 9000.0)])
    [event] = find_anomalies(gap, flat)
    assert event.kind == "OUT_OF_RANGE" and event.end == 54 and event.peak == 9000


def csv(values, name="temp"):
    return (f"time,{name},rpm\n" + "\n".join(f"T{i:03},{v:.3f},3000" for i, v in enumerate(values))).encode()


def send(client, user, machine, data, name="run.csv"):
    res = client.post("/api/data/upload", headers=user.headers, data={"machine_code": machine}, files={"file": (name, data)})
    assert res.status_code == 200, res.text
    return res.json()


def test_each_machine_has_its_own_baseline(client, make_user, machine):
    rng, user = np.random.default_rng(1), make_user()
    cool, hot = 40 + rng.normal(size=200), 90 + rng.normal(size=200)
    healthy = send(client, user, machine, csv(cool))
    assert healthy["baseline"] is None and healthy["anomalies"] == []  # nothing to compare with, so no claim

    url = f"/api/machines/{machine}/baseline"
    assert client.put(url, headers=make_user("OPERATOR").headers, json={"dataset_id": healthy["dataset_id"]}).status_code == 403
    res = client.put(url, headers=user.headers, json={"dataset_id": healthy["dataset_id"]})
    assert res.status_code == 200, res.text
    assert abs(res.json()["metrics"]["temp"]["center"] - 40) < 0.5

    assert send(client, user, machine, csv(40 + rng.normal(size=200)))["anomalies"] == []
    faulty = cool.copy(); faulty[100:140] = hot[100:140]
    [found] = send(client, user, machine, csv(faulty), "bad.csv")["anomalies"]
    assert found["metric"] == "temp" and found["start"] == "T100" and found["end"] == "T139" and found["peak"] > 85

    other = client.post("/api/machines", headers=user.headers, json={"machine_code": machine + "B", "name": "x", "category": "y"}).json()["machine_code"]
    oven = send(client, user, other, csv(hot))
    client.put(f"/api/machines/{other}/baseline", headers=user.headers, json={"dataset_id": oven["dataset_id"]})
    assert send(client, user, other, csv(90 + rng.normal(size=200)))["anomalies"] == []  # 90 is normal for this one


def test_a_new_baseline_rechecks_earlier_data(client, make_user, machine):
    rng, user = np.random.default_rng(2), make_user()
    bad = send(client, user, machine, csv(np.concatenate([40 + rng.normal(size=100), 70 + rng.normal(size=30)])), "bad.csv")
    good = send(client, user, machine, csv(40 + rng.normal(size=100)), "good.csv")
    client.put(f"/api/machines/{machine}/baseline", headers=user.headers, json={"dataset_id": good["dataset_id"]})
    saved = client.get(f"/api/data/datasets/{bad['dataset_id']}", headers=user.headers).json()
    assert len(saved["anomalies"]) == 1
    events = client.get(f"/api/machines/{machine}/timeline", headers=user.headers).json()
    assert {e["title"]: e["status"] for e in events} == {"bad.csv": "ANOMALY", "good.csv": "NORMAL"}


def test_baseline_rules(client, make_user, machine):
    user = make_user()
    short = send(client, user, machine, csv(range(5)))
    url = f"/api/machines/{machine}/baseline"
    assert client.put(url, headers=user.headers, json={"dataset_id": short["dataset_id"]}).status_code == 422
    assert client.put(url, headers=user.headers, json={"dataset_id": "nope"}).status_code == 404
