import os
from pathlib import Path

from alembic import command
from alembic.config import Config
import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1]
TEST_DB_URL = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql+psycopg://postgres@127.0.0.1:5432/dinospeak_test_db",
)

# Force all automated tests to use the isolated test database & upload directory
# BEFORE any app.db.session or app.main module is imported.
os.environ["DATABASE_URL"] = TEST_DB_URL
os.environ["UPLOAD_DIR"] = str(BACKEND_DIR / ".pytest_uploads" / "pdfs")
os.environ["GENERATED_PDF_DIR"] = str(BACKEND_DIR / ".pytest_uploads" / "generated_notes")
os.environ["PUBLISHED_PDF_DIR"] = str(BACKEND_DIR / ".pytest_uploads" / "published_notes")
os.environ["RENDERED_PAGES_DIR"] = str(BACKEND_DIR / ".pytest_uploads" / "rendered_pages")
os.environ["DIRECT_PDF_DIR"] = str(BACKEND_DIR / ".pytest_uploads" / "direct_pdfs")
# Isolated test-only admin & offline AI defaults (never burn Free Tier quota in automated tests)
os.environ["ADMIN_USERNAME"] = "pytest_admin"
os.environ["ADMIN_PASSWORD"] = "PytestOnly@Admin99"

from app.core.config import get_settings  # noqa: E402
from app.core.rate_limit import rate_limiter  # noqa: E402
from app.core.security import configure_single_owner_admin  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402

get_settings.cache_clear()


@pytest.fixture(scope="session", autouse=True)
def _migrate_isolated_test_database() -> None:
    """Ensure the separate test DB schema is up to date (Alembic on PostgreSQL, metadata on SQLite)."""
    if TEST_DB_URL.startswith("sqlite"):
        from app.db.base import Base
        from app.db.session import engine
        import app.models  # noqa: F401

        Base.metadata.create_all(bind=engine)
        return
    alembic_cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    command.upgrade(alembic_cfg, "head")


@pytest.fixture(autouse=True)
def _reset_rate_limiter_and_test_admin() -> None:
    rate_limiter.reset()
    settings = get_settings()
    with SessionLocal() as db:
        configure_single_owner_admin(
            db,
            username=settings.ADMIN_USERNAME,
            password=settings.ADMIN_PASSWORD,
        )
