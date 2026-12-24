"""Everything known about one machine, newest first."""
import os
import re
from datetime import datetime
from typing import List

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.access import readable_documents
from app.database.models import (
    Document, DocumentChunk, InspectionRecord, Investigation, Machine, MaintenanceRecord, Recommendation, SensorDataset, WorkOrder
)
from app.services.machine_records import describe_anomaly

def _event(kind: str, id: str, time, title: str, detail: str = "", status: str | None = None) -> dict:
    return {"type": kind, "id": id, "time": time, "title": title, "detail": detail, "status": status}

def documents_naming(db: Session, user: dict, code: str, limit: int = 20) -> List[Document]:
    """Readable documents that contain the machine code as a whole word."""
    rows = db.query(Document, DocumentChunk.content).join(DocumentChunk).filter(
        readable_documents(user), func.upper(DocumentChunk.content).contains(code.upper(), autoescape=True)
    ).order_by(Document.uploaded_at.desc()).limit(500)
    word = re.compile(rf"(?<![\w-]){re.escape(code)}(?![\w-])", re.I)
    found = {doc.id: doc for doc, content in rows if word.search(content)}
    return list(found.values())[:limit]

def machine_timeline(db: Session, user: dict, machine: Machine, limit: int = 200) -> List[dict]:
    def of(model):
        return db.query(model).filter(model.machine_id == machine.id)

    events = []
    for r in of(MaintenanceRecord):
        try:
            time, title = datetime.fromisoformat(r.date), "Maintenance record"
        except ValueError:
            time, title = None, f"Maintenance record ({r.date})"
        events.append(_event("MAINTENANCE", r.id, time, title, f"{r.issue}. {r.action_taken} ({r.technician})", r.status))
    for r in of(InspectionRecord).filter(InspectionRecord.model_name.isnot(None)):
        events.append(_event("INSPECTION", r.id, r.timestamp, "Picture inspection", r.observation, r.defect_severity))
    for r in of(SensorDataset):
        events.append(_event("SENSOR_DATA", r.id, r.uploaded_at, os.path.basename(r.file_path).split("_", 1)[-1],
                             f"{r.record_count} rows" + "".join(f"\n{describe_anomaly(a)}" for a in r.anomalies),
                             "ANOMALY" if r.anomalies else "NORMAL" if r.checked else None))
    for r in of(Recommendation):
        events.append(_event("RECOMMENDATION", r.id, r.created_at, r.title, f"Proposed by {r.author.email}", r.status))
        if r.work_order:
            o = r.work_order
            events.append(_event("WORK_ORDER", o.id, o.completed_at or o.created_at, f"WO-{o.number:05d}: {r.title}",
                                 o.completion_note or f"Approved by {r.decider.email}", o.status))
    investigations = of(Investigation).filter(Investigation.model_name.isnot(None))
    if user["role"] != "ADMIN":  # they quote documents only their author may be able to read
        investigations = investigations.filter(Investigation.created_by == user["user_id"])
    for r in investigations:
        events.append(_event("INVESTIGATION", r.id, r.created_at, r.issue[:200], r.probable_root_cause))
    for d in documents_naming(db, user, machine.machine_code):
        events.append(_event("DOCUMENT", d.id, d.uploaded_at, d.filename, f"Names this machine. {d.security_classification}"))
    events.sort(key=lambda e: e["time"] or datetime.min, reverse=True)
    return events[:limit]
