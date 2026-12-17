"""Secure local terminal utility to configure DinoSpeak's single authorized owner admin.

Stores a salted PBKDF2-SHA256 hash directly in PostgreSQL (`admin_accounts`),
disables all previous administrator accounts, revokes all active admin sessions,
and preserves all student records and learning data.

Usage (from d:\\DinoSpeak\\backend):
    d:\\DinoSpeak\\backend\\.venv\\Scripts\\python.exe scripts\\setup_admin.py
"""

import getpass
from pathlib import Path
import sys

from sqlalchemy import func, select

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.core.security import configure_single_owner_admin  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402
from app.models.admin import AdminAccount  # noqa: E402
from app.models.student import Student  # noqa: E402


def _remove_legacy_env_admin_keys(env_path: Path) -> None:
    if not env_path.exists():
        return
    remove_keys = {"ADMIN_USERNAME", "ADMIN_PASSWORD", "ADMIN_PASSWORD_HASH"}
    lines = env_path.read_text(encoding="utf-8").splitlines()
    filtered: list[str] = []
    for line in lines:
        stripped = line.strip()
        if stripped and not stripped.startswith("#") and "=" in stripped:
            key = stripped.split("=", 1)[0].strip()
            if key in remove_keys:
                continue
        filtered.append(line)
    env_path.write_text("\n".join(filtered).rstrip() + "\n", encoding="utf-8")


def main() -> int:
    print("============================================================")
    print("DinoSpeak Single Owner Administrator Setup (PostgreSQL)")
    print("============================================================")
    print("This will configure ONE authorized owner administrator account.")
    print("All previous admin accounts & sessions will be permanently disabled.")
    print("All student records & learning data will be preserved.\n")

    username = input("Admin Username: ").strip()
    if len(username) < 3 or len(username) > 64:
        print("Error: Admin Username must be between 3 and 64 characters.")
        return 1

    password = getpass.getpass("Admin Password (hidden): ")
    if len(password) < 8:
        print("Error: Admin Password must be at least 8 characters.")
        return 1

    confirm = getpass.getpass("Confirm Password (hidden): ")
    if password != confirm:
        print("Error: Passwords do not match.")
        return 1

    confirmation = input(
        f"\nConfirm configuring '{username}' as the sole active owner admin? [y/N]: "
    ).strip().lower()
    if confirmation not in {"y", "yes"}:
        print("Setup cancelled. No changes were applied.")
        return 1

    with SessionLocal() as db:
        account, disabled_count, revoked_sessions = configure_single_owner_admin(
            db, username=username, password=password
        )
        active_admins = int(
            db.execute(
                select(func.count(AdminAccount.id)).where(AdminAccount.is_active.is_(True))
            ).scalar_one()
        )
        preserved_students = int(db.execute(select(func.count(Student.id))).scalar_one())

    _remove_legacy_env_admin_keys(BACKEND_ROOT / ".env")

    print("\nSetup Complete:")
    print(f"- Active Owner Admin Username : {account.username}")
    print(f"- Active Admin Accounts Count : {active_admins}")
    print(f"- Previous Admins Disabled    : {disabled_count}")
    print(f"- Previous Sessions Revoked   : {revoked_sessions}")
    print(f"- Preserved Student Records   : {preserved_students}")
    print("- Password Storage            : Salted PBKDF2-SHA256 hash in PostgreSQL")
    print("\nYou can now sign in at: http://localhost:8081/admin/login")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
