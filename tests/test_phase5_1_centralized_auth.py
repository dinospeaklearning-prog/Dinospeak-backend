from fastapi.testclient import TestClient
from sqlalchemy import delete

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.main import app
from app.models.student import Student
from app.models.study import Subject

TEST_PHONES = ["9555000001", "9555000006", "9555000010", "9555000011", "9555000012"]
TEST_SUBJ_PREFIX = "__Pytest_P51_"


def _cleanup() -> None:
    with SessionLocal() as db:
        db.execute(delete(Subject).where(Subject.name.like(f"{TEST_SUBJ_PREFIX}%")))
        db.execute(delete(Student).where(Student.phone_number.in_(TEST_PHONES)))
        db.commit()


def test_registration_issues_session_and_tracks_real_db_progress() -> None:
    _cleanup()
    client = TestClient(app)

    try:
        tokens_by_class: dict[int, str] = {}
        for class_lvl, phone, name in (
            (1, "9555000001", "Ananya Class1"),
            (6, "9555000006", "Rohan Class6"),
            (12, "9555000012", "Karthik Class12"),
        ):
            reg = client.post(
                "/api/v1/students/register",
                json={
                    "full_name": name,
                    "phone_number": phone,
                    "class_level": class_lvl,
                    "location": "Chennai",
                    "passcode": "Dino1234",
                },
            )
            assert reg.status_code == 201
            reg_body = reg.json()
            assert reg_body["class_level"] == class_lvl
            assert reg_body["phone_number"] == phone
            assert reg_body["access_token"]
            tokens_by_class[class_lvl] = reg_body["access_token"]

        # Brand new student starts with real DB zeros (NOT hardcoded 245 / 80% / 7)
        c6_hdr = {"Authorization": f"Bearer {tokens_by_class[6]}"}
        me6_initial = client.get("/api/v1/student/me", headers=c6_hdr).json()
        assert me6_initial["class_level"] == 6
        assert me6_initial["total_xp"] == 0
        assert me6_initial["coins_balance"] == 0
        assert me6_initial["streak_days"] == 0
        assert me6_initial["practice_completed"] == 0

        # Without any second login, Class 6 unlocks /learning, /speaking, /games, /notes
        assert client.get("/api/v1/student/learning/dashboard", headers=c6_hdr).status_code == 200
        assert client.get("/api/v1/student/speaking/overview", headers=c6_hdr).status_code == 200
        games6 = client.get("/api/v1/student/games/hub", headers=c6_hdr)
        assert games6.status_code == 200
        assert games6.json()["class_level"] == 6
        assert client.get("/api/v1/student/notes", headers=c6_hdr).status_code == 200

        # Class 12 student gets Senior Study Notes Hub + Speaking + Games
        c12_hdr = {"Authorization": f"Bearer {tokens_by_class[12]}"}
        notes12 = client.get("/api/v1/student/notes", headers=c12_hdr)
        assert notes12.status_code == 200
        assert notes12.json()["class_level"] == 12
        assert notes12.json()["is_senior_hub"] is True
        assert client.get("/api/v1/student/games/hub", headers=c12_hdr).status_code == 200
        assert client.get("/api/v1/student/speaking/overview", headers=c12_hdr).status_code == 200

        # Play & submit a game round for Class 6 and confirm DB progress updates dynamically
        challenge = games6.json()["challenges"][0]
        answers = [{"item_id": p["id"], "answer": ""} for p in challenge["scramble_puzzles"]]
        submit_res = client.post(
            f"/api/v1/student/games/{challenge['game_type']}/submit",
            headers=c6_hdr,
            json={"challenge_id": challenge["id"], "answers": answers},
        )
        assert submit_res.status_code == 200

        me6_after = client.get("/api/v1/student/me", headers=c6_hdr).json()
        assert me6_after["total_xp"] >= 5
        assert me6_after["coins_balance"] >= 5
        assert me6_after["streak_days"] >= 1
        assert me6_after["practice_completed"] == 1
    finally:
        _cleanup()


def test_security_phone_alone_rejected_admin_blocked_and_class_10_12_isolation() -> None:
    _cleanup()
    client = TestClient(app)
    settings = get_settings()

    try:
        # Create a legacy student without pin_hash to verify phone alone still fails
        with SessionLocal() as db:
            legacy = Student(
                full_name="Legacy Student",
                phone_number="9555000010",
                class_level=10,
                location="Trichy",
                pin_hash=None,
            )
            db.add(legacy)
            db.commit()

        # Register Class 11 student with valid passcode
        reg11 = client.post(
            "/api/v1/students/register",
            json={
                "full_name": "Divya Class11",
                "phone_number": "9555000011",
                "class_level": 11,
                "location": "Coimbatore",
                "passcode": "Pass@1199",
            },
        )
        assert reg11.status_code == 201
        tok11 = reg11.json()["access_token"]
        hdr11 = {"Authorization": f"Bearer {tok11}"}

        # 1. Phone number alone (omitted or empty passcode) MUST NOT grant access
        assert (
            client.post("/api/v1/student/access", json={"phone_number": "9555000011"}).status_code
            == 422
        )
        assert (
            client.post(
                "/api/v1/student/access",
                json={"phone_number": "9555000011", "passcode": ""},
            ).status_code
            == 422
        )
        # Wrong passcode MUST fail with 401
        assert (
            client.post(
                "/api/v1/student/access",
                json={"phone_number": "9555000011", "passcode": "WrongPass"},
            ).status_code
            == 401
        )
        # Legacy student with no pin_hash MUST NOT authenticate without admin-set passcode
        assert (
            client.post(
                "/api/v1/student/access",
                json={"phone_number": "9555000010", "passcode": "anything"},
            ).status_code
            == 401
        )

        # Valid phone + passcode signs in without asking for class_level
        access_res = client.post(
            "/api/v1/student/access",
            json={"phone_number": "9555000011", "passcode": "Pass@1199"},
        )
        assert access_res.status_code == 200
        assert access_res.json()["class_level"] == 11
        valid_tok11 = access_res.json()["access_token"]
        valid_hdr11 = {"Authorization": f"Bearer {valid_tok11}"}

        # 2. Student token MUST NEVER access admin functionality
        for admin_path in (
            "/api/v1/admin/dashboard",
            "/api/v1/admin/students",
            "/api/v1/admin/subjects?class_level=11",
            "/api/v1/admin/materials?class_level=11",
            "/api/v1/admin/engagement/summary",
        ):
            assert client.get(admin_path, headers=valid_hdr11).status_code == 403

        # 3. Class 10-12 Smart Notes strictly isolated per registered class
        assert client.get("/api/v1/student/notes?class_level=10", headers=valid_hdr11).status_code == 403
        assert client.get("/api/v1/student/notes?class_level=12", headers=valid_hdr11).status_code == 403
        assert client.get("/api/v1/student/notes?class_level=5", headers=valid_hdr11).status_code == 403

        # Admin can set passcode for legacy Class 10 student and verify Class 10 vs 11 isolation
        admin_tok = client.post(
            "/api/v1/admin/login",
            json={"username": settings.ADMIN_USERNAME, "password": settings.ADMIN_PASSWORD},
        ).json()["access_token"]
        admin_hdr = {"Authorization": f"Bearer {admin_tok}"}

        with SessionLocal() as db:
            leg_id = db.query(Student.id).filter(Student.phone_number == "9555000010").scalar()
        set_res = client.post(
            f"/api/v1/admin/students/{leg_id}/passcode",
            headers=admin_hdr,
            json={"passcode": "Class10@Pass"},
        )
        assert set_res.status_code == 200

        tok10 = client.post(
            "/api/v1/student/access",
            json={"phone_number": "9555000010", "passcode": "Class10@Pass"},
        ).json()["access_token"]
        hdr10 = {"Authorization": f"Bearer {tok10}"}
        assert client.get("/api/v1/student/notes?class_level=11", headers=hdr10).status_code == 403
        assert client.get("/api/v1/student/notes?class_level=10", headers=hdr10).status_code == 200

        # 4. Logout revokes session token cleanly
        assert client.post("/api/v1/student/logout", headers=hdr11).status_code == 200
        assert client.get("/api/v1/student/me", headers=hdr11).status_code == 401
        assert client.get("/api/v1/student/games/hub", headers=hdr11).status_code == 401
    finally:
        _cleanup()
