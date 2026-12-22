"""Secure interactive CLI helper to create/update ONE temporary authorized Teacher account for testing.

Usage (from d:\\DinoSpeak\\backend):
    .\\.venv\\Scripts\\python.exe scripts\\setup_temp_teacher.py --email teacher@example.com --username teacher1 --name "Ms. Priya"
You will be prompted securely for the password (never hardcoded or echoed).
"""

from __future__ import annotations

import argparse
import getpass
from pathlib import Path
import sys

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from sqlalchemy import func, or_, select  # noqa: E402

from app.core.security import hash_password  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402
from app.models.teacher import TeacherAccount  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Configure a temporary authorized DinoSpeak teacher account.")
    parser.add_argument("--username", required=True, help="Unique teacher username (min 3 chars)")
    parser.add_argument("--email", required=True, help="Teacher email address")
    parser.add_argument("--name", required=True, help="Teacher full display name")
    parser.add_argument("--subject", default="", help="Optional subject specialty (e.g. English)")
    parser.add_argument("--classes", default="", help="Optional classes label (e.g. Pending Assignment)")
    parser.add_argument("--board", default="", help="Optional board label (e.g. State Board)")
    args = parser.parse_args()

    clean_user = args.username.strip().lower()
    clean_email = args.email.strip().lower()
    clean_name = " ".join(args.name.strip().split())
    if len(clean_user) < 3 or "@" not in clean_email or len(clean_name) < 2:
        print("Error: Provide valid --username (>=3 chars), --email, and --name.")
        return 1

    pw = getpass.getpass("Enter Teacher Password (min 8 chars, hidden): ")
    if len(pw) < 8:
        print("Error: Password must be at least 8 characters.")
        return 1
    confirm = getpass.getpass("Confirm Teacher Password (hidden): ")
    if pw != confirm:
        print("Error: Passwords do not match.")
        return 1

    hashed = hash_password(pw)
    with SessionLocal() as db:
        existing = db.execute(
            select(TeacherAccount).where(
                or_(
                    func.lower(TeacherAccount.username) == clean_user,
                    func.lower(TeacherAccount.email) == clean_email,
                )
            )
        ).scalar_one_or_none()

        if existing is not None:
            existing.username = clean_user
            existing.email = clean_email
            existing.full_name = clean_name
            existing.password_hash = hashed
            existing.subject_specialty = args.subject.strip()
            existing.assigned_classes_label = args.classes.strip()
            existing.board_preference = args.board.strip()
            existing.is_active = True
            db.commit()
            print(f"Updated temporary teacher account id={existing.id} (username={clean_user}).")
        else:
            teacher = TeacherAccount(
                username=clean_user,
                email=clean_email,
                full_name=clean_name,
                password_hash=hashed,
                subject_specialty=args.subject.strip(),
                assigned_classes_label=args.classes.strip(),
                board_preference=args.board.strip(),
                is_active=True,
                created_by_admin="setup_temp_teacher",
            )
            db.add(teacher)
            db.commit()
            db.refresh(teacher)
            print(f"Created temporary teacher account id={teacher.id} (username={clean_user}).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
