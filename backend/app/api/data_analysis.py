import os

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.machines import get_machine
from app.core.security import get_current_user_payload, require_uploader
from app.database.models import AuditLog, Machine, SensorDataset
from app.database.session import get_db
from app.services.sensor_service import anomaly_view, baseline_view, check_dataset, describe, read_table, set_baseline
from app.services.upload_service import save_upload

router = APIRouter(prefix="/api", tags=["Sensor Data"])

class BaselineChoice(BaseModel):
    dataset_id: str

def _summary(d: SensorDataset, code: str | None) -> dict:
    return {
        "dataset_id": d.id,
        "filename": os.path.basename(d.file_path).split("_", 1)[-1],
        "machine_code": code,
        "record_count": d.record_count,
        "uploaded_at": d.uploaded_at,
        "status": "NOT_CHECKED" if not d.checked else "ANOMALY" if d.anomalies else "NORMAL",
    }

def _detail(db: Session, d: SensorDataset, table) -> dict:
    code = db.get(Machine, d.machine_id).machine_code if d.machine_id else None
    return {**_summary(d, code), **describe(table), "baseline": baseline_view(db, d.machine_id),
            "anomalies": [anomaly_view(a) for a in sorted(d.anomalies, key=lambda a: a.start_row)]}

@router.post("/data/upload")
def upload_sensor_csv(
    file: UploadFile = File(...),
    machine_code: str = Form(""),
    user: dict = Depends(require_uploader),
    db: Session = Depends(get_db)
):
    """Store a CSV of readings and compare it with the machine's baseline, if there is one."""
    machine = get_machine(db, machine_code) if machine_code else None
    stored = save_upload(file, {".csv"})
    try:
        table = read_table(stored.path)
    except ValueError:  # pandas parser errors are ValueErrors
        os.remove(stored.path)
        raise HTTPException(status_code=422, detail="The file could not be read as a CSV table")

    dataset = SensorDataset(machine_id=machine.id if machine else None, file_path=stored.path, record_count=len(table))
    dataset.metrics_summary_json = describe(table)["statistics"]
    db.add(dataset)
    check_dataset(db, dataset, table)
    db.add(AuditLog(user_id=user["user_id"], action="SENSOR_DATA_UPLOAD", resource=f"CSV:{stored.filename}"[:255],
                    details=f"{len(table)} rows, {len(dataset.anomalies)} anomaly(ies)"))
    db.commit()
    return _detail(db, dataset, table)

@router.get("/data/datasets")
def list_sensor_datasets(user: dict = Depends(get_current_user_payload), db: Session = Depends(get_db)):
    rows = db.query(SensorDataset, Machine.machine_code).outerjoin(Machine, SensorDataset.machine_id == Machine.id)
    return [_summary(d, code) for d, code in rows.order_by(SensorDataset.uploaded_at.desc()).limit(200)]

@router.get("/data/datasets/{dataset_id}")
def get_sensor_dataset(dataset_id: str, user: dict = Depends(get_current_user_payload), db: Session = Depends(get_db)):
    dataset = db.get(SensorDataset, dataset_id)
    if not dataset:
        raise HTTPException(status_code=404, detail="Dataset not found")
    try:
        return _detail(db, dataset, read_table(dataset.file_path))
    except (OSError, ValueError):
        raise HTTPException(status_code=410, detail="The file of this dataset is no longer readable")

@router.put("/machines/{machine_code}/baseline")
def choose_baseline(machine_code: str, payload: BaselineChoice, user: dict = Depends(get_current_user_payload), db: Session = Depends(get_db)):
    """Declare one dataset as the healthy state of this machine."""
    if user["role"] not in ("ENGINEER", "MANAGER", "ADMIN"):
        raise HTTPException(status_code=403, detail="Only an engineer, a manager or an administrator can set a baseline")
    machine = get_machine(db, machine_code)
    result = set_baseline(db, machine, payload.dataset_id, user["user_id"])
    db.add(AuditLog(user_id=user["user_id"], action="BASELINE_SET", resource=f"Machine:{machine.machine_code}",
                    details=f"Dataset {payload.dataset_id}"))
    db.commit()
    return result
