"""Phase 5.1: search quality must not get worse, and the model part of the evaluation must work."""
import json
import os
import subprocess
import sys

BACKEND = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def run_evaluation(tmp_path, *args):
    out = tmp_path / "result.json"
    done = subprocess.run([sys.executable, "-m", "evals.run", "--output", str(out), *args], cwd=BACKEND,
                          capture_output=True, text=True, timeout=300)
    assert done.returncode == 0, done.stderr[-1500:]
    return json.loads(out.read_text())


def test_search_quality(tmp_path):
    rows = run_evaluation(tmp_path)["rows"]
    answerable = [r for r in rows if r["document"]]
    unanswerable = [r for r in rows if not r["document"]]
    assert len(rows) >= 30 and len(unanswerable) >= 10
    assert sum(r["rank"] == 1 for r in answerable) >= 0.9 * len(answerable)
    assert all(r["rank"] for r in answerable)
    assert sum(r["refused_by_search"] for r in answerable) <= 1
    assert sum(r["refused_by_search"] for r in unanswerable) >= 6


def test_model_part_measures_what_it_claims(tmp_path, model):
    """The test double cites source 1 and repeats it, so its score must equal the search ranking."""
    rows = run_evaluation(tmp_path, "--with-model")["rows"]
    asked = [r for r in rows if r["document"] and not r["refused_by_search"]]
    assert all(r["cites_the_right_passage"] == (r["rank"] == 1) for r in asked if r["rank"] == 1)
    assert model.requests


def test_evaluation_refuses_to_report_without_a_model(tmp_path, monkeypatch):
    monkeypatch.setenv("AI_BASE_URL", "http://127.0.0.1:9")
    done = subprocess.run([sys.executable, "-m", "evals.run", "--with-model"], cwd=BACKEND, capture_output=True, text=True, timeout=300)
    assert done.returncode == 1 and "not running" in done.stderr
