from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.ai.investigation import gather_evidence, investigate
from app.api.machines import get_machine
from app.core.config import settings
from app.core.security import get_current_user_payload, require_uploader
from app.database.models import AuditLog, Investigation, Machine
from app.database.session import get_db

router = APIRouter(prefix="/api/investigations", tags=["Root Cause Investigation"])

class NewInvestigation(BaseModel):
    machine_code: str = Field(min_length=1, max_length=50)
    issue: str = Field(min_length=5, max_length=2000)

def _view(inv: Investigation, machine_code: str) -> dict:
    return {
        "id": inv.id,
        "machine_code": machine_code,
        "issue": inv.issue,
        "summary": inv.probable_root_cause,
        "hypotheses": inv.hypotheses_json or [],
        "evidence": inv.evidence_json or [],
        "recommended_action": inv.recommendation,
        "missing_information": inv.missing_json or [],
        "model": inv.model_name,
        "created_at": inv.created_at,
    }

@router.post("/run")
def run_investigation(payload: NewInvestigation, user: dict = Depends(require_uploader), db: Session = Depends(get_db)):
    """Collect evidence about a machine and let the local model propose causes that refer to it."""
    machine = get_machine(db, payload.machine_code)
    sources = gather_evidence(db, user, machine, payload.issue)
    if not sources:
        raise HTTPException(status_code=422, detail="There is no evidence to work with. Upload a manual or a report "
                                                    "about this machine, or record an inspection first.")
    result = investigate(machine, payload.issue, sources)
    inv = Investigation(
        machine_id=machine.id,
        title=payload.issue[:200],
        issue=payload.issue,
        probable_root_cause=result["summary"],
        hypotheses_json=result["hypotheses"],
        evidence_json=[s.as_citation() for s in sources],
        recommendation=result["recommended_action"],
        missing_json=result["missing_information"],
        model_name=settings.TEXT_MODEL,
        created_by=user["user_id"]
    )
    db.add(inv)
    db.add(AuditLog(user_id=user["user_id"], action="AI_INVESTIGATION_RUN", resource=f"Machine:{machine.machine_code}",
                    details=f"{len(sources)} source(s), {len(result['hypotheses'])} hypothesis(es)"))
    db.commit()
    return _view(inv, machine.machine_code)

def _visible(db: Session, user: dict):
    """An investigation quotes documents its author may read, so only the author and administrators see it."""
    query = db.query(Investigation, Machine.machine_code).join(Machine).filter(Investigation.model_name.isnot(None))
    return query if user["role"] == "ADMIN" else query.filter(Investigation.created_by == user["user_id"])

@router.get("")
def list_investigations(user: dict = Depends(get_current_user_payload), db: Session = Depends(get_db)):
    return [{"id": i.id, "machine_code": code, "issue": i.issue, "summary": i.probable_root_cause, "created_at": i.created_at}
            for i, code in _visible(db, user).order_by(Investigation.created_at.desc()).limit(100)]

@router.get("/{investigation_id}")
def get_investigation(investigation_id: str, user: dict = Depends(get_current_user_payload), db: Session = Depends(get_db)):
    if not db.get(Investigation, investigation_id):
        raise HTTPException(status_code=404, detail="Investigation not found")
    row = _visible(db, user).filter(Investigation.id == investigation_id).first()
    if not row:
        raise HTTPException(status_code=403, detail="Only the person who ran this investigation can open it")
    return _view(*row)
