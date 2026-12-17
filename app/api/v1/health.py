from datetime import datetime, timezone

from fastapi import APIRouter, Response, status
from pydantic import BaseModel

from app.core.config import get_settings
from app.db.session import check_database_health

router = APIRouter(tags=["health"])


class DatabaseHealth(BaseModel):
    status: str
    detail: str


class HealthResponse(BaseModel):
    status: str
    service: str
    version: str
    environment: str
    timestamp: str
    database: DatabaseHealth


@router.get("/health", response_model=HealthResponse, summary="Liveness & dependency health check")
def health_check() -> HealthResponse:
    """Return service status and PostgreSQL connectivity without failing liveness."""
    settings = get_settings()
    db_ok, db_detail = check_database_health()

    return HealthResponse(
        status="ok" if db_ok else "degraded",
        service=settings.APP_NAME,
        version=settings.APP_VERSION,
        environment=settings.ENVIRONMENT,
        timestamp=datetime.now(timezone.utc).isoformat(),
        database=DatabaseHealth(
            status="connected" if db_ok else "unavailable",
            detail=db_detail,
        ),
    )


@router.get("/health/ready", response_model=HealthResponse, summary="Readiness check")
def readiness_check(response: Response) -> HealthResponse:
    """Return 200 when PostgreSQL is reachable, or 503 when unavailable."""
    settings = get_settings()
    db_ok, db_detail = check_database_health()
    if not db_ok:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE

    return HealthResponse(
        status="ready" if db_ok else "not_ready",
        service=settings.APP_NAME,
        version=settings.APP_VERSION,
        environment=settings.ENVIRONMENT,
        timestamp=datetime.now(timezone.utc).isoformat(),
        database=DatabaseHealth(
            status="connected" if db_ok else "unavailable",
            detail=db_detail,
        ),
    )
