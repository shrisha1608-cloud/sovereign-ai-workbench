from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from passlib.context import CryptContext
from sqlalchemy.orm import Session

from app.core.config import settings
from app.database.models import User
from app.database.session import get_db

pwd_context = CryptContext(schemes=["pbkdf2_sha256"], deprecated="auto")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")

def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plain password against stored hash."""
    return pwd_context.verify(plain_password, hashed_password)

def get_password_hash(password: str) -> str:
    """Generate a PBKDF2-SHA256 hash for a password."""
    return pwd_context.hash(password)

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    """Generate JWT access token."""
    lifetime = expires_delta or timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    payload = {**data, "exp": datetime.now(timezone.utc) + lifetime}
    return jwt.encode(payload, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)

def decode_access_token(token: str) -> Optional[Dict[str, Any]]:
    """Decode and validate a JWT access token."""
    try:
        return jwt.decode(token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM])
    except jwt.PyJWTError:
        return None

def get_current_user_payload(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> Dict[str, Any]:
    """The signed-in user. Role and department come from the database, not from
    the token, so deactivating or demoting someone takes effect immediately."""
    payload = decode_access_token(token) or {}
    user = db.get(User, payload["user_id"]) if payload.get("user_id") else None
    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials or token expired",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return {"sub": user.email, "user_id": user.id, "role": user.role, "department": user.department}

def check_rbac_permission(required_roles: list[str], user_role: str) -> bool:
    """Check if the user's role satisfies access requirements. ADMIN always does."""
    return user_role == "ADMIN" or user_role in required_roles

def require_admin(user: dict = Depends(get_current_user_payload)) -> Dict[str, Any]:
    if user["role"] != "ADMIN":
        raise HTTPException(status_code=403, detail="Only an administrator can do this")
    return user

def require_uploader(user: dict = Depends(get_current_user_payload)) -> Dict[str, Any]:
    if user["role"] not in ("ADMIN", "MANAGER", "ENGINEER", "INSPECTOR", "OPERATOR"):
        raise HTTPException(status_code=403, detail="Your role is read-only and cannot upload files")
    return user
