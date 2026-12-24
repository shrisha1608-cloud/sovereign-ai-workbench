from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.ai.providers import get_provider
from app.core.config import settings
from app.core.errors import UnavailableError
from app.core.security import get_current_user_payload, require_admin
from app.database.models import AuditLog
from app.database.session import get_db
from app.services.app_settings import save_app_setting
from app.services.embedding_service import MODEL_NAME

router = APIRouter(prefix="/api/models", tags=["Models"])

class ModelChoice(BaseModel):
    text_model: Optional[str] = Field(None, min_length=1, max_length=200)
    vision_model: Optional[str] = Field(None, min_length=1, max_length=200)

@router.get("")
def get_models(user: dict = Depends(get_current_user_payload)):
    """Which models are chosen, and which the model server really has."""
    try:
        installed, error = get_provider().installed_models(), None
    except UnavailableError as e:
        installed, error = [], e.message
    return {
        "provider": settings.AI_PROVIDER,
        "server_reachable": error is None,
        "error": error,
        "installed": installed,
        "text_model": {"name": settings.TEXT_MODEL, "installed": settings.TEXT_MODEL in installed},
        "vision_model": {"name": settings.VISION_MODEL, "installed": settings.VISION_MODEL in installed},
        "embedding_model": {"name": MODEL_NAME, "installed": True},
    }

@router.post("/configure")
def choose_models(payload: ModelChoice, user: dict = Depends(require_admin), db: Session = Depends(get_db)):
    """Choose among the installed models (ADMIN only)."""
    installed = get_provider().installed_models()
    for key, value in (("TEXT_MODEL", payload.text_model), ("VISION_MODEL", payload.vision_model)):
        if value is None:
            continue
        if value not in installed:
            raise HTTPException(status_code=422, detail=f"'{value}' is not installed on the model server")
        save_app_setting(db, key, value)
        db.add(AuditLog(user_id=user["user_id"], action="MODEL_CHANGE", resource=key, details=value))
    db.commit()
    return get_models(user)
