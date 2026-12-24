from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.machines import get_machine
from app.core.security import get_current_user_payload, require_uploader
from app.database.models import AuditLog, Machine, Recommendation, WorkOrder, utcnow
from app.database.session import get_db

router = APIRouter(prefix="/api", tags=["Recommendations and Work Orders"])

class NewRecommendation(BaseModel):
    machine_code: str = Field(min_length=1, max_length=50)
    title: str = Field(min_length=3, max_length=200, pattern=r"\S")
    description: str = Field(min_length=3, max_length=5000, pattern=r"\S")
    priority: Literal["LOW", "NORMAL", "HIGH", "URGENT"] = "NORMAL"
    source: Literal["MANUAL", "CHAT", "INSPECTION", "INVESTIGATION", "ANOMALY"] = "MANUAL"

class Approval(BaseModel):
    note: str = Field("", max_length=2000)

class Rejection(BaseModel):
    note: str = Field(min_length=1, max_length=2000, pattern=r"\S")

class WorkOrderUpdate(BaseModel):
    status: Literal["OPEN", "IN_PROGRESS", "DONE", "CANCELLED"]
    note: str = Field("", max_length=5000)

def require_approver(user: dict = Depends(get_current_user_payload)) -> dict:
    if user["role"] not in ("ADMIN", "MANAGER"):
        raise HTTPException(status_code=403, detail="Only a manager or an administrator can decide this")
    return user

def order_view(o: WorkOrder) -> dict:
    r = o.recommendation
    return {
        "id": o.id,
        "number": f"WO-{o.number:05d}",
        "machine_code": r.machine.machine_code,
        "title": r.title,
        "description": r.description,
        "priority": r.priority,
        "status": o.status,
        "approved_by": r.decider.email,
        "created_at": o.created_at,
        "completed_at": o.completed_at,
        "completion_note": o.completion_note,
    }

def recommendation_view(r: Recommendation) -> dict:
    return {
        "id": r.id,
        "machine_code": r.machine.machine_code,
        "title": r.title,
        "description": r.description,
        "priority": r.priority,
        "source": r.source,
        "status": r.status,
        "created_by": r.author.email,
        "created_at": r.created_at,
        "decided_by": r.decider.email if r.decider else None,
        "decided_at": r.decided_at,
        "decision_note": r.decision_note,
        "work_order": f"WO-{r.work_order.number:05d}" if r.work_order else None,
    }

@router.get("/recommendations")
def list_recommendations(status: Optional[str] = None, machine_code: Optional[str] = None,
                         user: dict = Depends(get_current_user_payload), db: Session = Depends(get_db)):
    query = db.query(Recommendation).join(Machine)
    if status:
        query = query.filter(Recommendation.status == status)
    if machine_code:
        query = query.filter(Machine.machine_code == machine_code.upper())
    return [recommendation_view(r) for r in query.order_by(Recommendation.created_at.desc()).limit(200)]

@router.post("/recommendations", status_code=201)
def create_recommendation(payload: NewRecommendation, user: dict = Depends(require_uploader), db: Session = Depends(get_db)):
    machine = get_machine(db, payload.machine_code)
    rec = Recommendation(machine_id=machine.id, created_by=user["user_id"], **payload.model_dump(exclude={"machine_code"}))
    db.add(rec)
    db.flush()
    db.add(AuditLog(user_id=user["user_id"], action="RECOMMENDATION_CREATED", resource=f"Recommendation:{rec.id}",
                    details=f"{machine.machine_code}: {rec.title}"))
    db.commit()
    return recommendation_view(rec)

def _decide(db: Session, user: dict, recommendation_id: str, status: str, note: str) -> Recommendation:
    """Move a recommendation out of PENDING. The WHERE clause lets only one of several requests succeed."""
    if not db.get(Recommendation, recommendation_id):
        raise HTTPException(status_code=404, detail="Recommendation not found")
    changed = db.execute(update(Recommendation).where(
        Recommendation.id == recommendation_id, Recommendation.status == "PENDING"
    ).values(status=status, decided_by=user["user_id"], decided_at=utcnow(), decision_note=note.strip() or None)).rowcount
    if not changed:
        db.rollback()
        raise HTTPException(status_code=409, detail="This recommendation has already been decided")
    db.add(AuditLog(user_id=user["user_id"], action=f"RECOMMENDATION_{status}", resource=f"Recommendation:{recommendation_id}",
                    details=note.strip() or None))
    return db.get(Recommendation, recommendation_id, populate_existing=True)

@router.post("/recommendations/{recommendation_id}/approve")
def approve(recommendation_id: str, payload: Approval, user: dict = Depends(require_approver), db: Session = Depends(get_db)):
    """The only place where a work order is created."""
    rec = _decide(db, user, recommendation_id, "APPROVED", payload.note)
    order = WorkOrder(recommendation_id=rec.id, number=(db.query(func.max(WorkOrder.number)).scalar() or 0) + 1)
    db.add(order)
    try:
        db.commit()
    except IntegrityError:  # another approval took the same number
        db.rollback()
        raise HTTPException(status_code=409, detail="Another work order was created at the same moment. Try again.")
    return {"recommendation": recommendation_view(rec), "work_order": order_view(order)}

@router.post("/recommendations/{recommendation_id}/reject")
def reject(recommendation_id: str, payload: Rejection, user: dict = Depends(require_approver), db: Session = Depends(get_db)):
    rec = _decide(db, user, recommendation_id, "REJECTED", payload.note)
    db.commit()
    return recommendation_view(rec)

@router.get("/work-orders")
def list_work_orders(machine_code: Optional[str] = None, user: dict = Depends(get_current_user_payload), db: Session = Depends(get_db)):
    query = db.query(WorkOrder).join(Recommendation).join(Machine)
    if machine_code:
        query = query.filter(Machine.machine_code == machine_code.upper())
    return [order_view(o) for o in query.order_by(WorkOrder.number.desc()).limit(200)]

@router.put("/work-orders/{order_id}")
def update_work_order(order_id: str, payload: WorkOrderUpdate, user: dict = Depends(require_uploader), db: Session = Depends(get_db)):
    order = db.get(WorkOrder, order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Work order not found")
    if order.status in ("DONE", "CANCELLED"):
        raise HTTPException(status_code=409, detail="This work order is closed")
    note = payload.note.strip()
    if payload.status == "CANCELLED":
        require_approver(user)
    if payload.status in ("DONE", "CANCELLED"):
        if not note:
            raise HTTPException(status_code=422, detail="Write down what was done, or why it was cancelled")
        order.completed_at = utcnow()
    order.status = payload.status
    order.completion_note = note or order.completion_note
    db.add(AuditLog(user_id=user["user_id"], action="WORK_ORDER_UPDATE", resource=f"WorkOrder:WO-{order.number:05d}",
                    details=f"{payload.status}: {note}" if note else payload.status))
    db.commit()
    return order_view(order)
