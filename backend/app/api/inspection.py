import os
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from PIL import Image
from sqlalchemy.orm import Session

from app.ai.vision import inspect_picture
from app.api.machines import get_machine
from app.core.config import settings
from app.core.errors import ServiceError
from app.core.security import get_current_user_payload, require_uploader
from app.database.models import AuditLog, InspectionRecord, Machine
from app.database.session import get_db
from app.services.upload_service import save_upload

router = APIRouter(prefix="/api/inspection", tags=["Visual Inspection"])

def inspection_view(r: InspectionRecord, machine_code: str) -> dict:
    component, _, condition = r.observation.partition(": ")
    return {
        "id": r.id,
        "machine_code": machine_code,
        "filename": os.path.basename(r.image_path).split("_", 1)[-1],
        "component": component,
        "visible_condition": condition,
        "image_quality": r.image_quality,
        "severity": r.defect_severity,
        "findings": r.findings_json or [],
        "recommended_action": r.recommended_action,
        "model": r.model_name,
        "timestamp": r.timestamp,
    }

@router.post("/analyze")
def analyze_inspection_image(
    file: UploadFile = File(...),
    machine_code: str = Form(...),
    user: dict = Depends(require_uploader),
    db: Session = Depends(get_db)
):
    """Look at a photograph with the local vision model and record what it reports."""
    machine = get_machine(db, machine_code)
    stored = save_upload(file, {".png", ".jpg", ".jpeg"})
    try:
        result = inspect_picture(stored.path)
    except (OSError, ValueError, Image.DecompressionBombError):
        os.remove(stored.path)
        raise HTTPException(status_code=422, detail="The picture is damaged or too large to open")
    except ServiceError:
        os.remove(stored.path)
        raise

    record = InspectionRecord(
        machine_id=machine.id,
        image_path=stored.path,
        observation=f"{result.component.replace(': ', ' ')}: {result.visible_condition}",
        defect_severity=result.severity,
        image_quality=result.image_quality,
        findings_json=[f.model_dump() for f in result.findings],
        recommended_action=result.recommended_action,
        model_name=settings.VISION_MODEL,
        created_by=user["user_id"]
    )
    db.add(record)
    db.add(AuditLog(user_id=user["user_id"], action="VISUAL_INSPECTION", resource=f"Machine:{machine.machine_code}",
                    details=f"{stored.filename}: {result.severity}, {len(result.findings)} finding(s)"))
    db.commit()
    return inspection_view(record, machine.machine_code)

@router.get("/history")
def list_inspection_history(machine_code: Optional[str] = None, user: dict = Depends(get_current_user_payload),
                            db: Session = Depends(get_db)):
    query = db.query(InspectionRecord, Machine.machine_code).join(Machine)
    if machine_code:
        query = query.filter(Machine.machine_code == machine_code.upper())
    # Records from before Phase 3 were not made by a model
    query = query.filter(InspectionRecord.model_name.isnot(None))
    return [inspection_view(r, code) for r, code in query.order_by(InspectionRecord.timestamp.desc()).limit(100)]
