"""Secure interactive terminal setup for connecting DinoSpeak to Supabase PostgreSQL.

Safely prompts for the Supabase PostgreSQL connection string (or password)
using hidden input, validates TLS connectivity (`sslmode=require`), backs up
and updates `backend/.env` without altering existing secrets (`GEMINI_API_KEY`,
`AUTH_SECRET_KEY`, etc.), runs `alembic upgrade head`, and optionally copies
existing local `Dinospeak_db` records into Supabase without modifying local data.

Usage (from d:\\DinoSpeak\\backend):
    d:\\DinoSpeak\\backend\\.venv\\Scripts\\python.exe scripts\\setup_supabase.py
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import getpass
from pathlib import Path
import shutil
import sys
from urllib.parse import quote, urlsplit, urlunsplit

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, func, select, text
from sqlalchemy.engine import Engine

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.core.config import get_settings  # noqa: E402
from app.db.base import Base  # noqa: E402
from app.db.postgres_url import (  # noqa: E402
    build_postgres_connect_args,
    is_supabase_host,
    normalize_database_url,
    sanitize_database_url,
)
import app.models  # noqa: F401, E402 - populate Base.metadata.sorted_tables

LOCAL_DEFAULT_DB_URL = "postgresql+psycopg://postgres@127.0.0.1:5432/Dinospeak_db"


def upsert_env_preserve_all(env_path: Path, updates: dict[str, str]) -> Path | None:
    """Back up existing .env and update or append keys without touching other settings."""
    backup_path: Path | None = None
    lines: list[str] = []
    if env_path.exists():
        ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        backup_path = env_path.with_name(f".env.bak.{ts}")
        shutil.copy2(env_path, backup_path)
        lines = env_path.read_text(encoding="utf-8").splitlines()

    updated_lines: list[str] = []
    seen: set[str] = set()
    for line in lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            updated_lines.append(line)
            continue
        key = stripped.split("=", 1)[0].strip()
        if key in updates:
            val = updates[key]
            formatted = f'"{val}"' if any(c in val for c in (" ", "#", "&", "?")) else val
            updated_lines.append(f"{key}={formatted}")
            seen.add(key)
        else:
            updated_lines.append(line)

    for key, val in updates.items():
        if key not in seen:
            formatted = f'"{val}"' if any(c in val for c in (" ", "#", "&", "?")) else val
            updated_lines.append(f"{key}={formatted}")

    env_path.write_text("\n".join(updated_lines).rstrip() + "\n", encoding="utf-8")
    return backup_path


def build_url_interactively() -> str | None:
    """Prompt securely for either full Supabase URI or individual fields."""
    print("Choose input mode:")
    print("  1. Paste full Supabase Postgres Connection String (hidden) [Recommended]")
    print("  2. Enter Host, Port, Username, and Password separately (auto-encodes special chars)")
    mode = input("Select 1 or 2 [1]: ").strip() or "1"

    if mode == "1":
        raw = getpass.getpass("\nSupabase Postgres URI (hidden): ").strip()
        if not raw:
            print("Error: Connection string cannot be empty.")
            return None
        if "[YOUR-PASSWORD]" in raw or "[PASSWORD]" in raw:
            print("Error: Replace [YOUR-PASSWORD] with your actual Supabase database password.")
            return None
        normalized = normalize_database_url(raw)
        if not normalized.startswith("postgresql+psycopg://"):
            print("Error: Must be a PostgreSQL connection string (postgresql://...).")
            return None
        return normalized

    host = input("\nSupabase Host (e.g. aws-0-ap-south-1.pooler.supabase.com): ").strip()
    if not host:
        print("Error: Host is required.")
        return None
    port_str = input("Port [5432 recommended for Session Pooler]: ").strip() or "5432"
    if not port_str.isdigit():
        print("Error: Port must be a number.")
        return None
    user = input("Username (e.g. postgres.<project_ref>): ").strip() or "postgres"
    db_name = input("Database Name [postgres]: ").strip() or "postgres"
    password = getpass.getpass("Database Password (hidden): ")
    if not password:
        print("Error: Password cannot be empty.")
        return None

    encoded_user = quote(user, safe=".")
    encoded_pw = quote(password, safe="")
    raw = f"postgresql+psycopg://{encoded_user}:{encoded_pw}@{host}:{int(port_str)}/{db_name}"
    return normalize_database_url(raw)


def verify_postgres_connection(db_url: str) -> tuple[bool, str]:
    """Verify PostgreSQL connectivity and return version/database info or diagnostics."""
    normalized = normalize_database_url(db_url)
    eng: Engine | None = None
    try:
        eng = create_engine(
            normalized,
            pool_pre_ping=True,
            connect_args=build_postgres_connect_args(normalized),
        )
        with eng.connect() as conn:
            row = conn.execute(
                text("SELECT version(), current_database(), current_user")
            ).fetchone()
            return True, f"{row[1]} as {row[2]} | {str(row[0]).split(',')[0]}"
    except Exception as exc:
        msg = str(exc)
        parts = urlsplit(normalized)
        hint = ""
        if is_supabase_host(parts.hostname) and (parts.hostname or "").startswith("db."):
            hint = (
                "\nHint: Direct db.<ref>.supabase.co often uses IPv6 only. "
                "In Supabase Dashboard -> Connect -> Method: Session pooler (port 5432) uses IPv4."
            )
        elif "password authentication failed" in msg.lower():
            hint = "\nHint: Verify your Supabase database password (or reset it in Project Settings -> Database)."
        return False, f"{msg}{hint}"
    finally:
        if eng is not None:
            eng.dispose()


def run_alembic_upgrade(db_url: str) -> None:
    """Run Alembic migrations against the specified database URL."""
    import os

    prev = os.environ.get("DATABASE_URL")
    os.environ["DATABASE_URL"] = normalize_database_url(db_url)
    get_settings.cache_clear()
    try:
        alembic_cfg = Config(str(BACKEND_ROOT / "alembic.ini"))
        alembic_cfg.set_main_option("script_location", str(BACKEND_ROOT / "alembic"))
        command.upgrade(alembic_cfg, "head")
    finally:
        if prev is None:
            os.environ.pop("DATABASE_URL", None)
        else:
            os.environ["DATABASE_URL"] = prev
        get_settings.cache_clear()


def harden_supabase_public_rls(target_url: str) -> list[str]:
    """Enable RLS and revoke anon/authenticated privileges on DinoSpeak tables in Supabase.

    Prevents public Supabase Data API access while FastAPI (connecting as postgres owner)
    retains full access.
    """
    normalized = normalize_database_url(target_url)
    parts = urlsplit(normalized)
    if not is_supabase_host(parts.hostname):
        return []

    table_names = [t.name for t in Base.metadata.sorted_tables] + ["alembic_version"]
    eng = create_engine(normalized, connect_args=build_postgres_connect_args(normalized))
    hardened: list[str] = []
    try:
        with eng.begin() as conn:
            roles = {
                row[0]
                for row in conn.execute(
                    text("SELECT rolname FROM pg_roles WHERE rolname IN ('anon', 'authenticated')")
                ).fetchall()
            }
            for tbl in table_names:
                exists = conn.execute(
                    text(
                        "SELECT 1 FROM pg_tables WHERE schemaname = 'public' AND tablename = :tbl"
                    ),
                    {"tbl": tbl},
                ).fetchone()
                if not exists:
                    continue
                conn.execute(text(f'ALTER TABLE public."{tbl}" ENABLE ROW LEVEL SECURITY'))
                if "anon" in roles:
                    conn.execute(text(f'REVOKE ALL ON TABLE public."{tbl}" FROM anon'))
                if "authenticated" in roles:
                    conn.execute(text(f'REVOKE ALL ON TABLE public."{tbl}" FROM authenticated'))
                hardened.append(tbl)
        return hardened
    finally:
        eng.dispose()


def copy_database_records(source_url: str, target_url: str) -> dict[str, int]:
    """Safely copy all rows from local PostgreSQL into empty target PostgreSQL tables.

    Never modifies or deletes rows in `source_url`. Resets PK sequences in `target_url`.
    """
    src_norm = normalize_database_url(source_url)
    dst_norm = normalize_database_url(target_url)

    src_engine = create_engine(src_norm, connect_args=build_postgres_connect_args(src_norm))
    dst_engine = create_engine(dst_norm, connect_args=build_postgres_connect_args(dst_norm))
    copied: dict[str, int] = {}

    try:
        with src_engine.connect() as src_conn, dst_engine.begin() as dst_conn:
            for table in Base.metadata.sorted_tables:
                existing = int(
                    dst_conn.execute(select(func.count()).select_from(table)).scalar_one()
                )
                if existing > 0:
                    copied[table.name] = 0
                    continue

                rows = [dict(r) for r in src_conn.execute(select(table)).mappings().all()]
                if not rows:
                    copied[table.name] = 0
                    continue

                for start in range(0, len(rows), 250):
                    dst_conn.execute(table.insert(), rows[start : start + 250])
                copied[table.name] = len(rows)

                # Reset PostgreSQL serial/identity sequence when table has an `id` column.
                if "id" in table.c:
                    dst_conn.execute(
                        text(
                            "SELECT setval(pg_get_serial_sequence(:tbl, 'id'), "
                            f"COALESCE((SELECT MAX(id) FROM {table.name}), 1), "
                            f"EXISTS (SELECT 1 FROM {table.name}))"
                        ),
                        {"tbl": table.name},
                    )
        return copied
    finally:
        src_engine.dispose()
        dst_engine.dispose()


def switch_back_to_local(env_path: Path) -> int:
    """Restore local PostgreSQL DATABASE_URL in backend/.env."""
    backup_path = upsert_env_preserve_all(env_path, {"DATABASE_URL": LOCAL_DEFAULT_DB_URL})
    print(f"Restored local DATABASE_URL in {env_path}")
    if backup_path:
        print(f"Previous .env backed up to: {backup_path}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Configure DinoSpeak Supabase PostgreSQL")
    parser.add_argument(
        "--restore-local",
        action="store_true",
        help="Switch backend/.env back to local Dinospeak_db safely",
    )
    args = parser.parse_args()

    env_path = BACKEND_ROOT / ".env"
    if args.restore_local:
        return switch_back_to_local(env_path)

    print("============================================================")
    print("DinoSpeak Supabase PostgreSQL Setup")
    print("============================================================")
    print("Scope    : PostgreSQL database only (keeps FastAPI auth & local files)")
    print("Recommended URI : Supabase -> Connect -> Session pooler (port 5432)")
    print("Security : Input is hidden; credentials are stored only in backend/.env\n")

    target_url = build_url_interactively()
    if not target_url:
        return 1

    print(f"\nTesting connection to {sanitize_database_url(target_url)} ...")
    ok, detail = verify_postgres_connection(target_url)
    if not ok:
        print(f"\nConnection FAILED:\n{detail}")
        return 1
    print(f"Connection OK: {detail}")

    confirm_save = input("\nSave this DATABASE_URL to backend/.env? [y/N]: ").strip().lower()
    if confirm_save not in {"y", "yes"}:
        print("Cancelled. No changes written to backend/.env.")
        return 1

    backup_path = upsert_env_preserve_all(env_path, {"DATABASE_URL": target_url})
    print(f"Saved DATABASE_URL to {env_path}")
    if backup_path:
        print(f"Backed up previous .env to {backup_path.name}")

    confirm_migrate = input("\nRun Alembic schema migrations on Supabase now? [Y/n]: ").strip().lower()
    if confirm_migrate in {"", "y", "yes"}:
        print("Running `alembic upgrade head` on Supabase...")
        run_alembic_upgrade(target_url)
        print("Schema migrations completed.")
        hardened = harden_supabase_public_rls(target_url)
        if hardened:
            print(
                f"Enabled RLS & locked down Data API access on {len(hardened)} public tables "
                "(FastAPI postgres owner access preserved)."
            )

    # Offer safe one-time copy from local Dinospeak_db if reachable
    local_ok, _ = verify_postgres_connection(LOCAL_DEFAULT_DB_URL)
    if local_ok:
        confirm_copy = (
            input(
                "\nCopy existing local Dinospeak_db records (students, admin, notes, progress) "
                "into empty Supabase tables? [y/N]: "
            )
            .strip()
            .lower()
        )
        if confirm_copy in {"y", "yes"}:
            print("Copying existing records (local Dinospeak_db stays untouched)...")
            copied = copy_database_records(LOCAL_DEFAULT_DB_URL, target_url)
            non_zero = {k: v for k, v in copied.items() if v > 0}
            print(f"Copied rows by table: {non_zero or 'none (tables already populated or empty)'}")

    print("\nNext step: Restart the DinoSpeak FastAPI backend on port 8000 so it uses Supabase.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
