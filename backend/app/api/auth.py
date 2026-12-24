import math
from datetime import timedelta
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import create_access_token, get_current_user_payload, get_password_hash, verify_password
from app.database.models import AuditLog, User, utcnow
from app.database.session import get_db

router = APIRouter(prefix="/api/auth", tags=["Authentication"])

MIN_PASSWORD_LENGTH = 12

# Checked when the email is unknown, so that both cases take the same time
_DUMMY_HASH = get_password_hash("no account has this password")

def normalise_email(email: str) -> str:
    return email.strip().lower()

class RegisterSchema(BaseModel):
    email: str = Field(max_length=200, pattern=r"^\s*[^@\s]+@[^@\s]+\s*$")
    password: str = Field(min_length=MIN_PASSWORD_LENGTH, max_length=200)
    full_name: str = Field(min_length=1, max_length=200)
    department: str = Field(min_length=1, max_length=100)
    role: Optional[str] = None  # accepted only so that it can be refused clearly

class TokenSchema(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: dict

@router.post("/register", status_code=202)
def register_user(payload: RegisterSchema, db: Session = Depends(get_db)):
    """Request an account. It cannot sign in until an administrator approves it."""
    if payload.role is not None:
        raise HTTPException(status_code=403, detail="Roles are assigned by an administrator")
    email = normalise_email(payload.email)
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(status_code=403, detail="This email already has an account. Sign in instead.")

    user = User(
        email=email,
        hashed_password=get_password_hash(payload.password),
        full_name=payload.full_name,
        role="VIEWER",
        department=payload.department,
        is_active=False
    )
    db.add(user)
    db.flush()
    db.add(AuditLog(user_id=user.id, action="USER_REGISTER", resource=f"User:{email}", details="Requested an account"))
    db.commit()
    return {"message": "Account requested. You can sign in once an administrator approves it."}

def _seconds_until_login_allowed(db: Session, email: str) -> int:
    """Count failed logins in the audit log, so the limit survives a restart
    and is shared by all server processes."""
    now = utcnow()
    window = timedelta(minutes=settings.LOGIN_WINDOW_MINUTES)
    recent = db.query(AuditLog.action, AuditLog.timestamp).filter(
        AuditLog.resource == f"Login:{email}",
        AuditLog.timestamp > now - window
    ).order_by(AuditLog.timestamp.desc()).limit(settings.LOGIN_MAX_FAILURES).all()

    if len(recent) < settings.LOGIN_MAX_FAILURES or any(r.action == "USER_LOGIN" for r in recent):
        return 0
    oldest = recent[-1].timestamp
    return max(1, math.ceil((oldest + window - now).total_seconds()))

async def _read_credentials(request: Request) -> tuple[str, str]:
    """Accept both a JSON body and form data."""
    try:
        if "application/json" in request.headers.get("content-type", ""):
            body = await request.json()
        else:
            body = await request.form()
        email = body.get("email") or body.get("username")
        password = body.get("password")
    except Exception:
        email = password = None
    if not (isinstance(email, str) and isinstance(password, str) and email and password
            and len(email) <= 200 and len(password) <= 200):
        raise HTTPException(status_code=400, detail="Enter an email and password")
    return normalise_email(email), password

def _authenticate(db: Session, email: str, password: str) -> dict:
    wait = _seconds_until_login_allowed(db, email)
    if wait:
        raise HTTPException(
            status_code=429,
            detail=f"Too many failed attempts. Try again in {math.ceil(wait / 60)} minute(s).",
            headers={"Retry-After": str(wait)}
        )

    user = db.query(User).filter(User.email == email).first()
    password_ok = verify_password(password, user.hashed_password if user else _DUMMY_HASH)
    if not user or not password_ok:
        db.add(AuditLog(user_id=user.id if user else None, action="LOGIN_FAILED", resource=f"Login:{email}",
                        status="FAILED", details="Incorrect email or password"))
        db.commit()
        raise HTTPException(status_code=401, detail="Incorrect email or password")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="This account is waiting for approval or has been deactivated")

    db.add(AuditLog(user_id=user.id, action="USER_LOGIN", resource=f"Login:{email}", details=f"Signed in as {user.role}"))
    db.commit()
    return {
        "access_token": create_access_token({"sub": user.email, "user_id": user.id}),
        "token_type": "bearer",
        "user": {
            "id": user.id,
            "email": user.email,
            "full_name": user.full_name,
            "role": user.role,
            "department": user.department
        }
    }

@router.post("/login", response_model=TokenSchema)
def login_user(credentials: tuple = Depends(_read_credentials), db: Session = Depends(get_db)):
    """Authenticate with email and password."""
    return _authenticate(db, *credentials)

@router.get("/me")
def get_current_user_profile(user_payload: dict = Depends(get_current_user_payload), db: Session = Depends(get_db)):
    """Return currently authenticated user profile."""
    user = db.get(User, user_payload["user_id"])
    return {
        "id": user.id,
        "email": user.email,
        "full_name": user.full_name,
        "role": user.role,
        "department": user.department,
        "is_active": user.is_active,
        "created_at": str(user.created_at)
    }

@router.post("/logout")
def logout_user(user_payload: dict = Depends(get_current_user_payload), db: Session = Depends(get_db)):
    """Record the sign-out. The browser discards the token, which otherwise expires by itself."""
    db.add(AuditLog(user_id=user_payload["user_id"], action="USER_LOGOUT", resource="AuthSystem", details="User logged out"))
    db.commit()
    return {"message": "Successfully logged out"}
