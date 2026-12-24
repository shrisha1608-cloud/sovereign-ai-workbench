from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.security import get_current_user_payload, require_uploader
from app.database.models import AuditLog, Machine
from app.database.session import get_db
from app.services.timeline import machine_timeline

router = APIRouter(prefix="/api/machines", tags=["Machines"])

class NewMachine(BaseModel):
    machine_code: str = Field(min_length=1, max_length=50, pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
    name: str = Field(min_length=1, max_length=200)
    category: str = Field(min_length=1, max_length=100)
    department: str = Field("", max_length=100)
    location: str = Field("", max_length=200)

def machine_view(m: Machine) -> dict:
    return {
        "id": m.id,
        "machine_code": m.machine_code,
        "name": m.name,
        "category": m.category,
        "department": m.department,
        "location": m.location,
        "registered_at": m.installed_at,
    }

def get_machine(db: Session, machine_code: str) -> Machine:
    machine = db.query(Machine).filter(Machine.machine_code == machine_code.strip().upper()).first()
    if not machine:
        raise HTTPException(status_code=404, detail=f"There is no machine with the code {machine_code[:50]}")
    return machine

@router.get("")
def list_machines(user: dict = Depends(get_current_user_payload), db: Session = Depends(get_db)):
    return [machine_view(m) for m in db.query(Machine).order_by(Machine.machine_code)]

@router.post("", status_code=201)
def register_machine(payload: NewMachine, user: dict = Depends(require_uploader), db: Session = Depends(get_db)):
    code = payload.machine_code.upper()
    if db.query(Machine).filter(Machine.machine_code == code).first():
        raise HTTPException(status_code=409, detail=f"{code} is already registered")
    machine = Machine(**{**payload.model_dump(), "machine_code": code})
    db.add(machine)
    db.add(AuditLog(user_id=user["user_id"], action="MACHINE_REGISTER", resource=f"Machine:{code}"))
    db.commit()
    return machine_view(machine)

@router.get("/{machine_code}")
def machine_detail(machine_code: str, user: dict = Depends(get_current_user_payload), db: Session = Depends(get_db)):
    return machine_view(get_machine(db, machine_code))

@router.get("/{machine_code}/timeline")
def get_timeline(machine_code: str, user: dict = Depends(get_current_user_payload), db: Session = Depends(get_db)):
    """Telemetry, inspections, investigations, recommendations, work orders, maintenance records and documents."""
    return machine_timeline(db, user, get_machine(db, machine_code))
