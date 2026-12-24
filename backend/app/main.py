import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api import (
    audit, auth, chat, dashboard, data_analysis, demo, documents, health, inspection,
    investigations, machines, models, search, security_status, settings as system_settings, users, work
)
from app.core.config import settings
from app.core.errors import ServiceError
from app.core.limits import BodySizeLimitMiddleware
from app.database.migrate import upgrade
from app.database.session import SessionLocal
from app.rag.vector_store import vector_store
from app.services.app_settings import load_app_settings
from app.services.ingestion_worker import IngestionWorker

logger = logging.getLogger(__name__)

@asynccontextmanager
async def lifespan(app: FastAPI):
    upgrade()
    with SessionLocal() as db:
        load_app_settings(db)
    app.state.worker = IngestionWorker()
    app.state.worker.start()
    yield
    app.state.worker.stop()
    vector_store.close()

app = FastAPI(
    title="Sovereign Industrial AI Workbench",
    version=settings.VERSION,
    lifespan=lifespan,
    # Development only: the docs page also loads its scripts from a public CDN
    docs_url="/docs" if settings.DEBUG else None,
    redoc_url=None,
    openapi_url="/openapi.json" if settings.DEBUG else None
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=False,  # sign-in uses a bearer token, not cookies
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)
app.add_middleware(BodySizeLimitMiddleware)

@app.exception_handler(ServiceError)
async def service_error(request: Request, exc: ServiceError):
    return JSONResponse({"detail": exc.message}, status_code=exc.status_code)

for module in (auth, users, chat, documents, search, machines, inspection, investigations, work, data_analysis, models,
               dashboard, security_status, audit, system_settings, demo, health):
    app.include_router(module.router)

@app.get("/")
def root_status():
    return {"project": settings.PROJECT_NAME, "version": settings.VERSION, "status": "RUNNING"}
