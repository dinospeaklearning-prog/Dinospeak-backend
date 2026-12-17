import logging
import os
from collections.abc import Generator

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import NullPool

from app.core.config import get_settings
from app.db.postgres_url import build_postgres_connect_args, normalize_database_url

logger = logging.getLogger("dinospeak.db")


def create_db_engine(database_url: str | None = None) -> Engine:
    """Create SQLAlchemy engine with safe connection pooling defaults."""
    settings = get_settings()
    url = normalize_database_url(database_url or settings.DATABASE_URL)
    connect_args = build_postgres_connect_args(url)

    kwargs: dict[str, object] = {
        "pool_pre_ping": settings.DB_POOL_PRE_PING,
        "echo": settings.DB_ECHO,
        "connect_args": connect_args,
    }
    if os.environ.get("VERCEL") or os.environ.get("VERCEL_ENV"):
        # Stateless serverless lambdas should not hold persistent pools against PgBouncer.
        kwargs["poolclass"] = NullPool

    return create_engine(url, **kwargs)


engine = create_db_engine()
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db() -> Generator[Session, None, None]:
    """Yield a database session per request and ensure cleanup."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def check_database_health() -> tuple[bool, str]:
    """Verify PostgreSQL connectivity using a lightweight SELECT 1 query."""
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return True, "PostgreSQL connection healthy"
    except SQLAlchemyError as exc:
        logger.warning("PostgreSQL health check failed: %s", exc.__class__.__name__)
        return False, f"Database unavailable ({exc.__class__.__name__})"
    except Exception as exc:  # pragma: no cover - defensive fallback
        logger.warning("Unexpected database health check error: %s", exc.__class__.__name__)
        return False, f"Database unavailable ({exc.__class__.__name__})"
