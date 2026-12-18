"""PostgreSQL and Supabase connection-string normalization helpers."""

from __future__ import annotations

from urllib.parse import parse_qsl, quote, unquote, urlencode, urlsplit, urlunsplit


def _encode_unquoted_userinfo(url: str) -> str:
    """Safely percent-encode unencoded password chars (like @, #, $) before the final host '@'."""
    scheme_sep = url.find("://")
    if scheme_sep == -1:
        return url
    scheme = url[:scheme_sep]
    rest = url[scheme_sep + 3 :]
    query_part = ""
    q_idx = rest.find("?")
    if q_idx != -1:
        query_part = rest[q_idx:]
        rest = rest[:q_idx]
    at_idx = rest.rfind("@")
    if at_idx == -1:
        return url
    userinfo = rest[:at_idx]
    host_and_after = rest[at_idx + 1 :] + query_part
    if ":" not in userinfo:
        return url
    user, raw_pw = userinfo.split(":", 1)
    # Only re-encode if password has raw unsafe characters (keep already-encoded passwords intact)
    if any(ch in raw_pw for ch in ("@", "#", "$", "[", "]", " ", "/")):
        # Decode first if partially encoded so we don't double-encode
        encoded_pw = quote(unquote(raw_pw), safe="")
        encoded_user = quote(unquote(user), safe=".")
        return f"{scheme}://{encoded_user}:{encoded_pw}@{host_and_after}"
    return url


def is_supabase_host(hostname: str | None) -> bool:
    """Return True when the hostname belongs to Supabase managed Postgres."""
    if not hostname:
        return False
    host = hostname.strip().lower()
    return host.endswith(".supabase.co") or host.endswith(".supabase.com")


def normalize_database_url(raw_url: str) -> str:
    """Normalize Postgres/Supabase URIs to use the installed psycopg v3 driver and TLS."""
    url = raw_url.strip().strip('"').strip("'")
    if not url:
        return url

    if url.startswith("postgres://"):
        url = "postgresql+psycopg://" + url[len("postgres://") :]
    elif url.startswith("postgresql://"):
        url = "postgresql+psycopg://" + url[len("postgresql://") :]
    elif url.startswith("postgresql+psycopg2://"):
        url = "postgresql+psycopg://" + url[len("postgresql+psycopg2://") :]

    if not url.startswith("postgresql"):
        return url

    url = _encode_unquoted_userinfo(url)

    try:
        parts = urlsplit(url)
    except ValueError:
        return url
    if is_supabase_host(parts.hostname):
        params = dict(parse_qsl(parts.query, keep_blank_values=True))
        if "sslmode" not in {k.lower() for k in params}:
            ordered = parse_qsl(parts.query, keep_blank_values=True)
            ordered.append(("sslmode", "require"))
            url = urlunsplit(
                (parts.scheme, parts.netloc, parts.path, urlencode(ordered), parts.fragment)
            )
    return url


def build_postgres_connect_args(url: str) -> dict[str, object]:
    """Return psycopg connect_args tuned for local Postgres and remote Supabase poolers."""
    if not url.startswith("postgresql"):
        return {}

    try:
        parts = urlsplit(url)
    except ValueError:
        return {"connect_timeout": 10}
    query_keys = {k.lower() for k, _ in parse_qsl(parts.query, keep_blank_values=True)}
    host = (parts.hostname or "").lower()
    is_local = host in {"127.0.0.1", "localhost", "::1"}

    connect_args: dict[str, object] = {}
    if "connect_timeout" not in query_keys:
        connect_args["connect_timeout"] = 2 if is_local else 10

    if is_supabase_host(host) and "sslmode" not in query_keys:
        connect_args["sslmode"] = "require"

    try:
        port = parts.port
    except ValueError:
        port = None

    # Supabase Transaction Pooler (PgBouncer port 6543) does not support named prepared statements.
    if port == 6543:
        connect_args["prepare_threshold"] = None

    return connect_args


def sanitize_database_url(url: str) -> str:
    """Mask any password in a database URI for safe terminal display and logs."""
    try:
        parts = urlsplit(url)
    except ValueError:
        return "<invalid-database-url>"
    if parts.password is None:
        return url
    user = parts.username or ""
    host = parts.hostname or ""
    port_suffix = ""
    try:
        if parts.port:
            port_suffix = f":{parts.port}"
    except ValueError:
        port_suffix = ""
    auth = f"{user}:***@" if user else "***@"
    masked_netloc = f"{auth}{host}{port_suffix}"
    return urlunsplit((parts.scheme, masked_netloc, parts.path, parts.query, parts.fragment))
