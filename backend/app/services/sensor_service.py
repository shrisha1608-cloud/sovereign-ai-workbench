import json

import numpy as np
import pandas as pd
from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.database.models import Anomaly, Machine, SensorBaseline, SensorDataset
from app.services.anomaly import Baseline, find_anomalies, make_baseline

CHART_POINTS = 500

def read_table(file_path: str) -> pd.DataFrame:
    """Raises ValueError if the file is not a table."""
    return pd.read_csv(file_path)

def metrics_of(df: pd.DataFrame) -> list:
    """Numeric columns, without the first one, which says when a reading was taken."""
    return [c for c in df.columns[1:] if pd.api.types.is_numeric_dtype(df[c]) and df[c].notna().any()]

def describe(df: pd.DataFrame) -> dict:
    statistics = {
        str(col): {
            "mean": round(float(df[col].mean()), 2),
            "min": round(float(df[col].min()), 2),
            "max": round(float(df[col].max()), 2),
            "std": round(float(df[col].std(ddof=0)), 2),
        }
        for col in metrics_of(df)
    }
    sample = df.iloc[::-(-len(df) // CHART_POINTS) or 1]
    # to_json writes missing values as null; plain floats would produce invalid JSON
    chart_data = json.loads(sample.to_json(orient="records"))
    return {"record_count": len(df), "columns": [str(c) for c in df.columns], "statistics": statistics, "chart_data": chart_data}

def check_dataset(db: Session, dataset: SensorDataset, df: pd.DataFrame) -> None:
    """Compare a dataset with its machine's baseline and replace the anomalies stored for it."""
    baselines = db.query(SensorBaseline).filter_by(machine_id=dataset.machine_id).all() if dataset.machine_id else []
    found = []
    labels = df.iloc[:, 0].astype(str)
    for b in baselines:
        if b.metric not in df.columns or not pd.api.types.is_numeric_dtype(df[b.metric]):
            continue
        for e in find_anomalies(df[b.metric].to_numpy(dtype=float), Baseline(b.center, b.spread, b.reading_count)):
            found.append(Anomaly(metric=b.metric, kind=e.kind, start_label=labels.iloc[e.start][:100],
                                 end_label=labels.iloc[e.end][:100], start_row=e.start, peak=e.peak, score=e.score))
    dataset.anomalies = found
    dataset.checked = bool(baselines)

def set_baseline(db: Session, machine: Machine, dataset_id: str, user_id: str) -> dict:
    """Declare a dataset healthy, then check all of the machine's data against it again."""
    dataset = db.query(SensorDataset).filter_by(id=dataset_id, machine_id=machine.id).first()
    if not dataset:
        raise HTTPException(status_code=404, detail="This machine has no such dataset")
    df = read_table(dataset.file_path)
    baselines = {m: make_baseline(df[m].to_numpy(dtype=float)) for m in metrics_of(df)}
    baselines = {m: b for m, b in baselines.items() if b}
    if not baselines:
        raise HTTPException(status_code=422, detail="A baseline needs a numeric column with at least 30 readings")
    db.query(SensorBaseline).filter_by(machine_id=machine.id).delete()
    for metric, b in baselines.items():
        db.add(SensorBaseline(machine_id=machine.id, metric=str(metric), center=b.center, spread=b.spread,
                              reading_count=b.count, dataset_id=dataset.id, created_by=user_id))
    db.flush()
    for other in db.query(SensorDataset).filter_by(machine_id=machine.id):
        try:
            check_dataset(db, other, read_table(other.file_path))
        except (OSError, ValueError):
            other.checked = False  # its file is gone or unreadable, so nothing can be said about it
            other.anomalies = []
    return baseline_view(db, machine.id)

def baseline_view(db: Session, machine_id: str | None) -> dict | None:
    rows = db.query(SensorBaseline).filter_by(machine_id=machine_id).all() if machine_id else []
    if not rows:
        return None
    return {
        "dataset_id": rows[0].dataset_id,
        "created_at": rows[0].created_at,
        "metrics": {b.metric: {"center": round(b.center, 3), "spread": round(b.spread, 3), "readings": b.reading_count} for b in rows},
    }

def anomaly_view(a: Anomaly) -> dict:
    return {"metric": a.metric, "kind": a.kind, "start": a.start_label, "end": a.end_label, "peak": round(a.peak, 3), "score": a.score}
