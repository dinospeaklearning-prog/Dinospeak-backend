from functools import lru_cache
from pathlib import Path
import secrets
from typing import Literal

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.db.postgres_url import normalize_database_url

BACKEND_DIR = Path(__file__).resolve().parents[2]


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

    UPLOAD_DIR: str = str(BACKEND_DIR / "uploads" / "pdfs")
    GENERATED_PDF_DIR: str = str(BACKEND_DIR / "uploads" / "generated_notes")
    PUBLISHED_PDF_DIR: str = str(BACKEND_DIR / "uploads" / "published_notes")
    RENDERED_PAGES_DIR: str = str(BACKEND_DIR / "uploads" / "rendered_pages")
    MAX_PDF_SIZE_MB: int = 25
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "auto"
    GEMINI_MAX_RPM: int = 12

    CORS_ORIGINS: list[str] = [
        "http://localhost:8081",
        "http://localhost:8082",
        "http://localhost:19006",
        "http://localhost:3000",
        "http://192.168.0.171:8081",
        "http://192.168.0.171:8082",
    ]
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
    def ensure_dev_secret(cls, value: str) -> str:
        if value:
            return value
        return secrets.token_urlsafe(32)


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
