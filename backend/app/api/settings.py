from fastapi import APIRouter, Depends

from app.core.config import settings
from app.core.security import require_admin

router = APIRouter(prefix="/api/settings", tags=["Settings"])

@router.get("")
def get_system_settings(user: dict = Depends(require_admin)):
    """The configuration this server is running with. It is changed in .env, not here."""
    return {
        "version": settings.VERSION,
        "environment": settings.ENVIRONMENT,
        "debug": settings.DEBUG,
        "demo_mode": settings.DEMO_MODE,
        "allow_external_apis": settings.ALLOW_EXTERNAL_APIS,
        "ai_provider": settings.AI_PROVIDER,
        "vector_store": "Qdrant server" if settings.QDRANT_URL else "Qdrant local folder",
        "max_upload_mb": settings.MAX_UPLOAD_MB,
        "session_minutes": settings.ACCESS_TOKEN_EXPIRE_MINUTES,
        "login_max_failures": settings.LOGIN_MAX_FAILURES,
        "login_window_minutes": settings.LOGIN_WINDOW_MINUTES,
    }
