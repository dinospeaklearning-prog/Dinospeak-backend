from functools import lru_cache
import os
from pathlib import Path
from typing import Literal

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.db.postgres_url import normalize_database_url

BACKEND_DIR = Path(__file__).resolve().parents[2]


def get_runtime_storage_root() -> Path:
    """Use BACKEND_DIR locally, or /tmp/dinospeak when deployed on read-only serverless hosts."""
    if os.environ.get("VERCEL") or os.environ.get("VERCEL_ENV") or not os.access(BACKEND_DIR, os.W_OK):
        return Path("/tmp/dinospeak")
    return BACKEND_DIR


_DEFAULT_STORAGE_ROOT = get_runtime_storage_root()


class Settings(BaseSettings):
    """Application settings loaded from environment variables and .env files."""

    model_config = SettingsConfigDict(
        env_file=str(BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    APP_NAME: str = "DinoSpeak API"
    APP_VERSION: str = "0.1.0"
    ENVIRONMENT: Literal["development", "staging", "production", "test"] = "development"
    LOG_LEVEL: str = "INFO"
    API_V1_PREFIX: str = "/api/v1"

    DATABASE_URL: str = (
        "postgresql+psycopg://postgres@127.0.0.1:5432/Dinospeak_db"
    )
    DB_POOL_PRE_PING: bool = True
    DB_ECHO: bool = False

    ADMIN_USERNAME: str = "admin"
    ADMIN_PASSWORD: str = ""
    ADMIN_PASSWORD_HASH: str = ""
    AUTH_SECRET_KEY: str = ""
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 120
    RATE_LIMIT_ENABLED: bool = True
    RATE_LIMIT_AUTH_PER_MINUTE: int = 60

    PAYMENT_ENABLED: bool = False
    RAZORPAY_KEY_ID: str = ""
    RAZORPAY_KEY_SECRET: str = ""
    RAZORPAY_WEBHOOK_SECRET: str = ""
    RAZORPAY_CURRENCY: str = "INR"

    UPLOAD_DIR: str = str(_DEFAULT_STORAGE_ROOT / "uploads" / "pdfs")
    GENERATED_PDF_DIR: str = str(_DEFAULT_STORAGE_ROOT / "uploads" / "generated_notes")
    PUBLISHED_PDF_DIR: str = str(_DEFAULT_STORAGE_ROOT / "uploads" / "published_notes")
    RENDERED_PAGES_DIR: str = str(_DEFAULT_STORAGE_ROOT / "uploads" / "rendered_pages")
    DIRECT_PDF_DIR: str = str(_DEFAULT_STORAGE_ROOT / "uploads" / "direct_pdfs")
    MAX_PDF_SIZE_MB: int = 25

    CORS_ORIGINS: list[str] = [
        "http://localhost:8081",
        "http://localhost:8082",
        "http://localhost:19006",
        "http://localhost:3000",
        "http://192.168.0.171:8081",
        "http://192.168.0.171:8082",
    ]
    CORS_ORIGIN_REGEX: str = r"^https://[a-zA-Z0-9-]+\.vercel\.app$"
    CORS_ALLOW_CREDENTIALS: bool = True

    @field_validator("DATABASE_URL", mode="after")
    @classmethod
    def normalize_db_url(cls, value: str) -> str:
        return normalize_database_url(value)

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def parse_cors_origins(cls, value: str | list[str]) -> list[str]:
        if isinstance(value, str):
            stripped = value.strip()
            if not stripped:
                return []
            if stripped.startswith("["):
                import json

                parsed = json.loads(stripped)
                if isinstance(parsed, list):
                    return [str(item).strip() for item in parsed if str(item).strip()]
            return [origin.strip() for origin in stripped.split(",") if origin.strip()]
        return value


    @field_validator("AUTH_SECRET_KEY", mode="after")
    @classmethod
    def normalize_secret(cls, value: str) -> str:
        return (value or "").strip()


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
