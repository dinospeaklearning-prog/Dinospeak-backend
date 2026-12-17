# DinoSpeak Backend

FastAPI backend service for **DinoSpeak** using **SQLAlchemy 2.0**, **Alembic**, and **PostgreSQL / Supabase**.

## Structure

```text
Dinospeak-backend/
├── app/               # FastAPI routers, SQLAlchemy models, Pydantic schemas & AI/PDF/Academy services
├── alembic/           # Database schema migration scripts
├── scripts/           # Setup utilities (admin, Gemini Free Tier, Supabase Postgres, restricted proxy)
├── tests/             # Pytest suite (runs against isolated test database)
├── alembic.ini        # Alembic configuration
├── Dockerfile         # Container build definition for cloud deployment
├── pyproject.toml     # Project metadata & pytest config
├── requirements.txt   # Python dependencies
└── .env.example       # Safe environment variable template
```

## Quick Start

```powershell
# 1. Create virtual environment & install dependencies
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# 2. Configure environment variables (never commit .env)
Copy-Item .env.example .env

# 3. Run database migrations (Alembic)
alembic upgrade head

# 4. Start FastAPI server
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

## Environment Variables

See [`.env.example`](./.env.example):
- `DATABASE_URL`: PostgreSQL / Supabase connection string (`postgresql+psycopg://...`)
- `AUTH_SECRET_KEY`: Signing secret for student & admin session tokens
- `GEMINI_API_KEY` *(optional)*: Free-tier Gemini API key for AI Tutor & Smart Notes enhancement
- `CORS_ORIGINS`: Allowed frontend origins JSON list

## Health & Testing

- Health check: `GET /api/v1/health`
- Run tests (against isolated `TEST_DATABASE_URL`): `pytest -q`
- Verify migrations: `alembic check`
