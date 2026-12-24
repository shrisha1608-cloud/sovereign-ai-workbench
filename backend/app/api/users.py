from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.database.session import get_db
from app.database.models import User, AuditLog
from app.core.security import get_current_user_payload, check_rbac_permission, require_admin
from app.schemas.user import UserOut, UserUpdate

router = APIRouter(prefix="/api/users", tags=["User Management"])

@router.get("", response_model=List[UserOut])
def list_all_users(user_payload: dict = Depends(get_current_user_payload), db: Session = Depends(get_db)):
    """List all registered users (ADMIN / MANAGER only)."""
    if not check_rbac_permission(["ADMIN", "MANAGER"], user_payload.get("role", "")):
        raise HTTPException(status_code=403, detail="Insufficient clearance for user management")

    users = db.query(User).order_by(User.created_at.desc()).all()
    return users

@router.get("/{user_id}", response_model=UserOut)
def get_user_by_id(user_id: str, user_payload: dict = Depends(get_current_user_payload), db: Session = Depends(get_db)):
    """Get a user profile: your own, or anyone's as an administrator."""
    if user_id != user_payload["user_id"] and user_payload["role"] != "ADMIN":
        raise HTTPException(status_code=403, detail="You can only view your own profile")
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user

@router.put("/{user_id}", response_model=UserOut)
def update_user(user_id: str, payload: UserUpdate, user_payload: dict = Depends(require_admin), db: Session = Depends(get_db)):
    """Update user role, department, or status (ADMIN only)."""
    if user_id == user_payload["user_id"] and (payload.role not in (None, "ADMIN") or payload.is_active is False):
        raise HTTPException(status_code=403, detail="You cannot remove your own administrator access")

    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    if payload.full_name is not None:
        user.full_name = payload.full_name
    if payload.role is not None:
        user.role = payload.role
    if payload.department is not None:
        user.department = payload.department
    if payload.is_active is not None:
        user.is_active = payload.is_active

    db.add(AuditLog(user_id=user_payload["user_id"], action="USER_UPDATE", resource=f"User:{user.email}", details=f"role={user.role}, department={user.department}, active={user.is_active}"))
    db.commit()
    db.refresh(user)
    return user

@router.delete("/{user_id}")
def delete_user(user_id: str, user_payload: dict = Depends(require_admin), db: Session = Depends(get_db)):
    """Deactivate or remove user (ADMIN only)."""
    if user_id == user_payload["user_id"]:
        raise HTTPException(status_code=403, detail="You cannot deactivate your own account")

    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    user.is_active = False
    db.add(AuditLog(user_id=user_payload["user_id"], action="USER_DEACTIVATE", resource=f"User:{user.email}", details="Deactivated user account"))
    db.commit()
    return {"message": f"User {user.email} deactivated successfully"}
