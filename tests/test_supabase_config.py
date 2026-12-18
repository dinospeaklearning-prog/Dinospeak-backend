"""Unit & isolated integration tests for Supabase PostgreSQL configuration helpers."""

from pathlib import Path

from app.core.config import Settings
from app.db.postgres_url import (
    build_postgres_connect_args,
    is_supabase_host,
    normalize_database_url,
    sanitize_database_url,
)
from scripts.setup_supabase import harden_supabase_public_rls, upsert_env_preserve_all


def test_supabase_url_normalization_and_ssl() -> None:
    raw = "postgres://postgres.projref:MySecret%40123@aws-0-ap-south-1.pooler.supabase.com:5432/postgres"
    normalized = normalize_database_url(raw)
    assert normalized.startswith("postgresql+psycopg://")
    assert "sslmode=require" in normalized
    assert is_supabase_host("aws-0-ap-south-1.pooler.supabase.com") is True
    assert is_supabase_host("db.abcdefghijklmnop.supabase.co") is True
    assert is_supabase_host("127.0.0.1") is False

    masked = sanitize_database_url(normalized)
    assert "MySecret%40123" not in masked
    assert ":***@aws-0-ap-south-1.pooler.supabase.com:5432/postgres" in masked


def test_connect_args_for_local_vs_supabase_and_pgbouncer() -> None:
    local_args = build_postgres_connect_args(
        "postgresql+psycopg://postgres@127.0.0.1:5432/Dinospeak_db"
    )
    assert local_args["connect_timeout"] == 2
    assert "sslmode" not in local_args
    assert "prepare_threshold" not in local_args

    pooler_args = build_postgres_connect_args(
        "postgresql+psycopg://postgres.ref:pw@aws-0-us-east-1.pooler.supabase.com:6543/postgres"
    )
    assert pooler_args["connect_timeout"] == 10
    assert pooler_args["sslmode"] == "require"
    assert pooler_args["prepare_threshold"] is None


def test_settings_normalizes_database_url_without_losing_percent_encoding() -> None:
    cfg = Settings(
        DATABASE_URL="postgresql://postgres.ref:p%40ss@db.xyz.supabase.co:5432/postgres"
    )
    assert cfg.DATABASE_URL == (
        "postgresql+psycopg://postgres.ref:p%40ss@db.xyz.supabase.co:5432/postgres?sslmode=require"
    )


def test_upsert_env_preserves_existing_keys(tmp_path: Path) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text(
        'GEMINI_API_KEY="AIzaTestKey1234567890"\n'
        'AUTH_SECRET_KEY="keep-this-secret"\n'
        'DATABASE_URL="postgresql+psycopg://postgres@127.0.0.1:5432/Dinospeak_db"\n',
        encoding="utf-8",
    )

    backup = upsert_env_preserve_all(
        env_file,
        {
            "DATABASE_URL": (
                "postgresql+psycopg://postgres.ref:pw@aws-0-ap-south-1.pooler.supabase.com:5432/postgres?sslmode=require"
            )
        },
    )
    assert backup is not None and backup.exists()
    content = env_file.read_text(encoding="utf-8")
    assert 'GEMINI_API_KEY="AIzaTestKey1234567890"' in content
    assert 'AUTH_SECRET_KEY="keep-this-secret"' in content
    assert "aws-0-ap-south-1.pooler.supabase.com:5432/postgres?sslmode=require" in content


def test_harden_supabase_rls_skips_non_supabase_hosts() -> None:
    assert (
        harden_supabase_public_rls("postgresql+psycopg://postgres@127.0.0.1:5432/dinospeak_test_db")
        == []
    )


def test_normalize_database_url_auto_encodes_raw_special_password_chars() -> None:
    raw = "postgresql://postgres.ref:Pass@#123$@aws-1-eu-west-1.pooler.supabase.com:6543/postgres"
    normalized = normalize_database_url(raw)
    assert normalized == (
        "postgresql+psycopg://postgres.ref:Pass%40%23123%24@aws-1-eu-west-1.pooler.supabase.com:6543/postgres?sslmode=require"
    )
    args = build_postgres_connect_args(normalized)
    assert args["prepare_threshold"] is None
    assert args["connect_timeout"] == 10
    assert "sslmode=require" in normalized


