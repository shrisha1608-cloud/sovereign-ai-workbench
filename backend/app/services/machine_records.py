"""The plant's own records about a machine, as (title, text) pairs for a model to read."""
from typing import List, Tuple

from sqlalchemy.orm import Session

from app.database.models import Anomaly, InspectionRecord, Machine, MaintenanceRecord, Recommendation, SensorDataset, WorkOrder

Records = List[Tuple[str, str]]

def work_records(db: Session, machine: Machine, limit: int = 5) -> Records:
    records = []
    orders = db.query(WorkOrder).join(Recommendation).filter(Recommendation.machine_id == machine.id)
    for o in orders.order_by(WorkOrder.number.desc()).limit(limit):
        note = f" Result: {o.completion_note}" if o.completion_note else ""
        records.append((f"Work order WO-{o.number:05d} of {o.created_at:%Y-%m-%d}",
                        f"{o.recommendation.title}. {o.recommendation.description} Status: {o.status}.{note}"))
    for r in db.query(MaintenanceRecord).filter_by(machine_id=machine.id).order_by(MaintenanceRecord.date.desc()).limit(limit):
        records.append((f"Maintenance record {r.date}", f"Issue: {r.issue}. Action: {r.action_taken}. Status: {r.status}."))
    return records

def inspection_records(db: Session, machine: Machine, limit: int = 5) -> Records:
    rows = db.query(InspectionRecord).filter(InspectionRecord.machine_id == machine.id, InspectionRecord.model_name.isnot(None))
    return [(f"Picture inspection {r.timestamp:%Y-%m-%d}",
             f"{r.observation} Severity: {r.defect_severity}. Suggested: {r.recommended_action}")
            for r in rows.order_by(InspectionRecord.timestamp.desc()).limit(limit)]

def describe_anomaly(a: Anomaly) -> str:
    what = "far outside its normal range" if a.kind == "OUT_OF_RANGE" else "shifted away from its normal average"
    return f"{a.metric} was {what} from {a.start_label} to {a.end_label} (peak {a.peak:g})."

def sensor_records(db: Session, machine: Machine, limit: int = 2) -> Records:
    rows = db.query(SensorDataset).filter_by(machine_id=machine.id).order_by(SensorDataset.uploaded_at.desc()).limit(limit)
    return [(f"Sensor data uploaded {r.uploaded_at:%Y-%m-%d}",
             f"{r.record_count} rows. " + " ".join(
                 f"{name}: lowest {s['min']}, average {s['mean']}, highest {s['max']}."
                 for name, s in (r.metrics_summary_json or {}).items())
             + " " + (" ".join(describe_anomaly(a) for a in r.anomalies) if r.anomalies
                      else "No anomaly against the machine's baseline." if r.checked else "Not compared: the machine has no baseline."))
            for r in rows]

def machine_records(db: Session, machine: Machine) -> Records:
    return work_records(db, machine) + inspection_records(db, machine) + sensor_records(db, machine)
