import shutil
import time

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.ai.providers import get_provider
from app.core.config import settings
from app.core.errors import UnavailableError
from app.core.security import get_current_user_payload
from app.database.session import get_db
from app.rag.vector_store import vector_store

router = APIRouter(tags=["Health"])

_started = time.monotonic()

@router.get("/health")
def health_check(db: Session = Depends(get_db)):
    """For container health checks: answers 200 only if the database does too."""
    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError:
        raise HTTPException(status_code=503, detail="The database is not reachable")
    return {"status": "healthy"}

def _check(name: str, probe) -> dict:
    started = time.monotonic()
    try:
        ok, detail = True, probe()
    except UnavailableError as e:
        ok, detail = False, e.message
    except SQLAlchemyError:
        ok, detail = False, "The database is not reachable"
    return {"name": name, "ok": ok, "detail": detail, "latency_ms": round((time.monotonic() - started) * 1000)}

@router.get("/api/system/health")
def get_system_health(user: dict = Depends(get_current_user_payload), db: Session = Depends(get_db)):
    """Every line is measured when this is called."""
    def database():
        db.execute(text("SELECT 1"))
        return db.get_bind().dialect.name

    def index():
        return f"{vector_store.count()} vector(s)"

    def model(name):
        def probe():
            if name not in get_provider().installed_models():
                raise UnavailableError(f"{name} is not installed on the model server")
            return name
        return probe

    checks = [
        _check("Database", database),
        _check("Search index", index),
        _check("Text model", model(settings.TEXT_MODEL)),
        _check("Vision model", model(settings.VISION_MODEL)),
    ]
    disk = shutil.disk_usage(settings.STORAGE_PATH)
    return {
        "status": "HEALTHY" if all(c["ok"] for c in checks) else "DEGRADED",
        "checks": checks,
        "uptime_seconds": round(time.monotonic() - _started),
        "disk_free_gb": round(disk.free / 1e9, 1),
        "disk_total_gb": round(disk.total / 1e9, 1),
        "external_apis_allowed": settings.ALLOW_EXTERNAL_APIS,
    }
