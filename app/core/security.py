import base64
from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import json
import os
import secrets
import threading
from typing import Any
from uuid import uuid4

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.db.session import SessionLocal, get_db
from app.models.admin import AdminAccount, AdminSession, SystemRuntimeSecret
from app.models.teacher import TeacherAccount, TeacherSession

bearer_scheme = HTTPBearer(auto_error=False)
_REVOKED_LOCK = threading.Lock()
_REVOKED_JTIS: set[str] = set()
_SECRET_LOCK = threading.Lock()
_SHARED_SECRET_CACHE: str = ""
_FALLBACK_RUNTIME_SECRET: str = ""


def get_signing_secret(settings: Settings) -> str:
    """Return explicit AUTH_SECRET_KEY or a shared secret persisted in PostgreSQL."""
    explicit = (settings.AUTH_SECRET_KEY or "").strip()
    if explicit:
        return explicit
    global _SHARED_SECRET_CACHE, _FALLBACK_RUNTIME_SECRET
    if _SHARED_SECRET_CACHE:
        return _SHARED_SECRET_CACHE
    with _SECRET_LOCK:
        if _SHARED_SECRET_CACHE:
            return _SHARED_SECRET_CACHE
        try:
            with SessionLocal() as db:
                row = db.execute(
                    select(SystemRuntimeSecret).where(
                        SystemRuntimeSecret.secret_key == "auth_signing_secret"
                    )
                ).scalar_one_or_none()
                if row and row.secret_value:
                    _SHARED_SECRET_CACHE = row.secret_value
                    return _SHARED_SECRET_CACHE
                candidate = secrets.token_urlsafe(48)
                try:
                    db.add(
                        SystemRuntimeSecret(
                            secret_key="auth_signing_secret",
                            secret_value=candidate,
                        )
                    )
                    db.commit()
                    _SHARED_SECRET_CACHE = candidate
                    return _SHARED_SECRET_CACHE
                except Exception:
                    db.rollback()
                    reread = db.execute(
                        select(SystemRuntimeSecret).where(
                            SystemRuntimeSecret.secret_key == "auth_signing_secret"
                        )
                    ).scalar_one_or_none()
                    if reread and reread.secret_value:
                        _SHARED_SECRET_CACHE = reread.secret_value
                        return _SHARED_SECRET_CACHE
        except Exception:
            pass
        if not _FALLBACK_RUNTIME_SECRET:
            _FALLBACK_RUNTIME_SECRET = secrets.token_urlsafe(32)
        return _FALLBACK_RUNTIME_SECRET


def hash_password(password: str, iterations: int = 200_000) -> str:
    """Hash a password using PBKDF2-HMAC-SHA256 with a random 16-byte salt."""
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return (
        f"pbkdf2_sha256${iterations}$"
        f"{_b64url_encode(salt)}${_b64url_encode(digest)}"
    )


def verify_password_hash(password: str, stored_hash: str) -> bool:
    """Verify plaintext password against a stored PBKDF2-SHA256 hash."""
    try:
        scheme, iter_str, salt_b64, digest_b64 = stored_hash.split("$", 3)
        if scheme != "pbkdf2_sha256":
            return False
        iterations = int(iter_str)
        salt = _b64url_decode(salt_b64)
        expected = _b64url_decode(digest_b64)
        actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
        return hmac.compare_digest(actual, expected)
    except Exception:
        return False


def revoke_token(jti: str) -> None:
    """Revoke an active bearer token ID for the current server session."""
    if not jti:
        return
    with _REVOKED_LOCK:
        _REVOKED_JTIS.add(jti)


def is_token_revoked(jti: str | None) -> bool:
    if not jti:
        return False
    with _REVOKED_LOCK:
        return jti in _REVOKED_JTIS


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(encoded: str) -> bytes:
    padding = "=" * (-len(encoded) % 4)
    return base64.urlsafe_b64decode(f"{encoded}{padding}".encode("ascii"))


def verify_admin_credentials(
    db: Session, username: str, password: str
) -> AdminAccount | None:
    """Validate credentials strictly against the single active PostgreSQL AdminAccount."""
    active_admin = db.execute(
        select(AdminAccount).where(AdminAccount.is_active.is_(True))
    ).scalar_one_or_none()
    if active_admin is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Owner administrator account is not configured. Run backend/scripts/setup_admin.py.",
        )

    username_ok = hmac.compare_digest(username.strip(), active_admin.username)
    if not username_ok:
        return None
    if not verify_password_hash(password, active_admin.password_hash):
        return None
    return active_admin


def _sign_payload_with_meta(
    extra_claims: dict[str, Any],
    settings: Settings,
    expires_minutes: int | None = None,
) -> tuple[str, int, str, datetime]:
    now = datetime.now(timezone.utc)
    ttl_minutes = expires_minutes or settings.ACCESS_TOKEN_EXPIRE_MINUTES
    expires_delta = timedelta(minutes=ttl_minutes)
    expires_at = now + expires_delta
    jti = uuid4().hex

    payload = {
        **extra_claims,
        "jti": jti,
        "iat": int(now.timestamp()),
        "exp": int(expires_at.timestamp()),
    }
    payload_bytes = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode(
        "utf-8"
    )
    payload_segment = _b64url_encode(payload_bytes)
    secret = get_signing_secret(settings)
    signature = hmac.new(
        secret.encode("utf-8"),
        payload_segment.encode("ascii"),
        hashlib.sha256,
    ).digest()
    token = f"{payload_segment}.{_b64url_encode(signature)}"
    return token, int(expires_delta.total_seconds()), jti, expires_at


def _sign_payload(
    extra_claims: dict[str, Any],
    settings: Settings,
    expires_minutes: int | None = None,
) -> tuple[str, int]:
    token, expires_in, _, _ = _sign_payload_with_meta(
        extra_claims, settings, expires_minutes=expires_minutes
    )
    return token, expires_in


def create_admin_session_token(
    db: Session,
    admin_account: AdminAccount,
    settings: Settings,
) -> tuple[str, int]:
    """Create signed admin bearer token backed by a revocable PostgreSQL session."""
    token, expires_in, jti, expires_at = _sign_payload_with_meta(
        {
            "sub": admin_account.username,
            "role": "admin",
            "admin_id": admin_account.id,
        },
        settings,
    )
    now = datetime.now(timezone.utc)
    admin_account.last_login_at = now
    db.add(
        AdminSession(
            admin_id=admin_account.id,
            jti=jti,
            is_revoked=False,
            expires_at=expires_at,
        )
    )
    db.commit()
    return token, expires_in


def revoke_admin_session(db: Session, jti: str | None) -> None:
    """Revoke an administrator session both in PostgreSQL and in memory."""
    if not jti:
        return
    revoke_token(jti)
    now = datetime.now(timezone.utc)
    db.execute(
        update(AdminSession)
        .where(AdminSession.jti == jti, AdminSession.is_revoked.is_(False))
        .values(is_revoked=True, revoked_at=now)
    )
    db.commit()


def configure_single_owner_admin(
    db: Session, username: str, password: str
) -> tuple[AdminAccount, int, int]:
    """Configure exactly one active owner admin in PostgreSQL and revoke all prior sessions."""
    cleaned_user = username.strip()
    if len(cleaned_user) < 3:
        raise ValueError("Admin Username must be at least 3 characters.")
    if len(password) < 8:
        raise ValueError("Admin Password must be at least 8 characters.")

    now = datetime.now(timezone.utc)
    prev_active_res = db.execute(
        update(AdminAccount)
        .where(AdminAccount.is_active.is_(True))
        .values(is_active=False, updated_at=now)
    )
    disabled_count = int(prev_active_res.rowcount or 0)

    revoked_res = db.execute(
        update(AdminSession)
        .where(AdminSession.is_revoked.is_(False))
        .values(is_revoked=True, revoked_at=now)
    )
    revoked_count = int(revoked_res.rowcount or 0)

    db.flush()
    hashed = hash_password(password)
    existing = db.execute(
        select(AdminAccount).where(AdminAccount.username == cleaned_user)
    ).scalar_one_or_none()
    if existing is not None:
        existing.password_hash = hashed
        existing.is_active = True
        existing.updated_at = now
        existing.last_login_at = None
        account = existing
    else:
        account = AdminAccount(
            username=cleaned_user,
            password_hash=hashed,
            is_active=True,
        )
        db.add(account)

    db.commit()
    db.refresh(account)
    return account, disabled_count, revoked_count


def create_access_token(
    subject: str, role: str, settings: Settings
) -> tuple[str, int]:
    """Create an HMAC-SHA256 signed bearer token with expiration."""
    return _sign_payload({"sub": subject, "role": role}, settings)


def create_student_access_token(
    *,
    student_id: int,
    class_level: int,
    full_name: str,
    settings: Settings,
    expires_minutes: int | None = None,
) -> tuple[str, int]:
    """Create an HMAC-SHA256 signed student token scoped strictly to one class."""
    return _sign_payload(
        {
            "sub": f"student:{student_id}",
            "student_id": student_id,
            "class_level": class_level,
            "name": full_name,
            "role": "student",
        },
        settings,
        expires_minutes=expires_minutes,
    )


def decode_verified_token(token: str, settings: Settings) -> dict[str, Any]:
    """Verify HMAC signature and token expiration."""
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired authentication token.",
        headers={"WWW-Authenticate": "Bearer"},
    )

    parts = token.split(".")
    if len(parts) != 2:
        raise unauthorized

    payload_segment, signature_segment = parts
    secret = get_signing_secret(settings)
    expected_sig = hmac.new(
        secret.encode("utf-8"),
        payload_segment.encode("ascii"),
        hashlib.sha256,
    ).digest()

    try:
        provided_sig = _b64url_decode(signature_segment)
        if not hmac.compare_digest(provided_sig, expected_sig):
            raise unauthorized
        payload = json.loads(_b64url_decode(payload_segment).decode("utf-8"))
    except Exception as exc:
        raise unauthorized from exc

    if not isinstance(payload, dict):
        raise unauthorized

    exp = payload.get("exp")
    if not isinstance(exp, int) or datetime.now(timezone.utc).timestamp() >= exp:
        raise unauthorized
    if is_token_revoked(payload.get("jti")):
        raise unauthorized

    return payload


def verify_access_token(token: str, settings: Settings) -> dict[str, Any]:
    """Verify token signature, expiration, and admin role."""
    payload = decode_verified_token(token, settings)
    if payload.get("role") != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin privileges required.",
        )
    return payload


def require_admin(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    """FastAPI dependency enforcing single active PostgreSQL owner admin & live session."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Admin authentication required.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    payload = verify_access_token(credentials.credentials, settings)
    admin_id = payload.get("admin_id")
    jti = payload.get("jti")
    if not isinstance(admin_id, int) or not isinstance(jti, str) or not jti:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or superseded administrator session.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    active_admin = db.execute(
        select(AdminAccount).where(
            AdminAccount.id == admin_id,
            AdminAccount.is_active.is_(True),
        )
    ).scalar_one_or_none()
    if active_admin is None or active_admin.username != payload.get("sub"):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Administrator account is inactive or superseded.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    session_row = db.execute(
        select(AdminSession).where(
            AdminSession.admin_id == active_admin.id,
            AdminSession.jti == jti,
            AdminSession.is_revoked.is_(False),
        )
    ).scalar_one_or_none()
    if session_row is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Administrator session has been revoked. Please sign in again.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    expires_at = session_row.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if datetime.now(timezone.utc) >= expires_at:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Administrator session has expired. Please sign in again.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return payload


def require_student(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    """FastAPI dependency scoping student access strictly to their registered class."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Student authentication required.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    payload = decode_verified_token(credentials.credentials, settings)
    class_level = payload.get("class_level")
    if (
        payload.get("role") != "student"
        or not isinstance(class_level, int)
        or not (1 <= class_level <= 12)
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Valid student access token required.",
        )
    return payload


def verify_teacher_credentials(
    db: Session, identifier: str, password: str
) -> TeacherAccount | None:
    """Validate teacher login strictly against active TeacherAccount rows by email or username."""
    cleaned = " ".join((identifier or "").strip().split()).lower()
    if not cleaned or not password:
        return None
    teacher = db.execute(
        select(TeacherAccount).where(
            or_(
                func.lower(TeacherAccount.email) == cleaned,
                func.lower(TeacherAccount.username) == cleaned,
            )
        )
    ).scalar_one_or_none()
    if teacher is None or not teacher.is_active:
        return None
    if not verify_password_hash(password, teacher.password_hash):
        return None
    return teacher


def create_teacher_session_token(
    db: Session,
    teacher: TeacherAccount,
    settings: Settings,
    *,
    remember_me: bool = False,
) -> tuple[str, int]:
    """Create a revocable PostgreSQL-backed bearer token scoped exclusively to role='teacher'."""
    ttl_minutes = 60 * 24 * 14 if remember_me else settings.ACCESS_TOKEN_EXPIRE_MINUTES
    token, expires_in, jti, expires_at = _sign_payload_with_meta(
        {
            "sub": teacher.username,
            "role": "teacher",
            "teacher_id": teacher.id,
        },
        settings,
        expires_minutes=ttl_minutes,
    )
    now = datetime.now(timezone.utc)
    teacher.last_login_at = now
    db.add(
        TeacherSession(
            teacher_id=teacher.id,
            jti=jti,
            remember_me=bool(remember_me),
            is_revoked=False,
            expires_at=expires_at,
        )
    )
    db.commit()
    return token, expires_in


def revoke_teacher_session(db: Session, jti: str | None) -> None:
    """Revoke an active teacher session immediately in PostgreSQL and memory."""
    if not jti:
        return
    revoke_token(jti)
    now = datetime.now(timezone.utc)
    db.execute(
        update(TeacherSession)
        .where(TeacherSession.jti == jti, TeacherSession.is_revoked.is_(False))
        .values(is_revoked=True, revoked_at=now)
    )
    db.commit()


def require_teacher(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    """FastAPI dependency enforcing an active TeacherAccount and unrevoked TeacherSession."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Teacher authentication required.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    payload = decode_verified_token(credentials.credentials, settings)
    if payload.get("role") != "teacher":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Teacher Portal privileges required.",
        )
    teacher_id = payload.get("teacher_id")
    jti = payload.get("jti")
    if not isinstance(teacher_id, int) or not isinstance(jti, str) or not jti:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid teacher session token.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    teacher = db.execute(
        select(TeacherAccount).where(
            TeacherAccount.id == teacher_id,
            TeacherAccount.is_active.is_(True),
        )
    ).scalar_one_or_none()
    if teacher is None or teacher.username != payload.get("sub"):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Teacher account is inactive or no longer valid.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    session_row = db.execute(
        select(TeacherSession).where(
            TeacherSession.teacher_id == teacher.id,
            TeacherSession.jti == jti,
            TeacherSession.is_revoked.is_(False),
        )
    ).scalar_one_or_none()
    if session_row is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Teacher session has been signed out or revoked. Please sign in again.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    expires_at = session_row.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if datetime.now(timezone.utc) >= expires_at:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Teacher session has expired. Please sign in again.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return payload
