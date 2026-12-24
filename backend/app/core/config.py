import os
from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import List, Literal

_BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
_PUBLISHED_SECRET = "sovereign_secret_key_sih_2026_industrial_workbench_987654321"

class Settings(BaseSettings):
    PROJECT_NAME: str = "Sovereign Industrial AI Workbench"
    VERSION: str = "1.0.0"
    ENVIRONMENT: str = "development"
    PORT: int = 8000
    DEBUG: bool = False
    DEMO_MODE: bool = False  # allows an administrator to load the demo dataset

    # Data Sovereignty Controls
    ALLOW_EXTERNAL_APIS: bool = False

    # Local model server
    AI_PROVIDER: Literal["ollama", "llama_cpp", "vllm"] = "ollama"
    AI_BASE_URL: str = "http://localhost:11434"
    TEXT_MODEL: str = "qwen2.5:latest"
    VISION_MODEL: str = "llava:latest"
    AI_TEMPERATURE: float = 0.1
    AI_MAX_TOKENS: int = 1024
    AI_CONTEXT_TOKENS: int = 8192
    AI_TIMEOUT: int = 180  # longest silence, in seconds, before giving up on the model

    # Retrieval: weaker matches are not shown to the model (see backend/evals)
    MIN_EVIDENCE_SCORE: float = 0.4

    # Authentication & JWT
    JWT_SECRET: str = ""  # required, see the validator below
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 480
    LOGIN_MAX_FAILURES: int = 5
    LOGIN_WINDOW_MINUTES: int = 15

    # Signs the audit log. When empty, the key is derived from JWT_SECRET, and changing
    # JWT_SECRET then makes older entries unverifiable.
    AUDIT_KEY: str = ""

    # Uploads
    MAX_UPLOAD_MB: int = Field(50, ge=1, le=90)  # frontend/next.config.js passes at most 100 MB

    # Database
    DATABASE_URL: str = "sqlite:///./sovereign_workbench.db"

    # Filesystem Paths
    BASE_DIR: str = _BACKEND_DIR
    STORAGE_PATH: str = os.path.join(BASE_DIR, "data", "uploads")
    DEMO_DATA_PATH: str = os.path.join(BASE_DIR, "data", "demo")

    # Vector storage: a Qdrant server, or a local folder when QDRANT_URL is empty
    QDRANT_URL: str = ""
    QDRANT_PATH: str = os.path.join(BASE_DIR, "data", "qdrant")

    CORS_ORIGINS: List[str] = ["http://localhost:3000", "http://127.0.0.1:3000"]

    # .env lives in the project root; backend/.env, if present, overrides it.
    # Rejected values are secrets, so error messages must not print them.
    model_config = SettingsConfigDict(
        env_file=(os.path.join(os.path.dirname(_BACKEND_DIR), ".env"), os.path.join(_BACKEND_DIR, ".env")),
        extra="ignore",
        validate_default=True,
        hide_input_in_errors=True,
    )

    @field_validator("JWT_SECRET")
    @classmethod
    def _strong_secret(cls, value: str) -> str:
        if len(value) < 32 or value == _PUBLISHED_SECRET:
            raise ValueError(
                "JWT_SECRET must be set to a private random value of at least 32 characters. "
                "Create one with: python -c \"import secrets; print(secrets.token_hex(32))\" and put it in .env"
            )
        return value

    @field_validator("CORS_ORIGINS")
    @classmethod
    def _no_wildcard_origin(cls, value: List[str]) -> List[str]:
        if "*" in value:
            raise ValueError("CORS_ORIGINS must list exact origins, not *")
        return value

settings = Settings()

# Ensure directories exist
os.makedirs(settings.STORAGE_PATH, exist_ok=True)
os.makedirs(settings.DEMO_DATA_PATH, exist_ok=True)
