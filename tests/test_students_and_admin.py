from fastapi.testclient import TestClient
from sqlalchemy import delete

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.main import app
from app.models.student import Student

TEST_PHONES = [
    "+919900011101",
    "+919900011102",
    "9900011103",
]


def _cleanup_test_students() -> None:
    with SessionLocal() as db:
        db.execute(delete(Student).where(Student.phone_number.in_(TEST_PHONES)))
        db.commit()


def test_live_postgresql_health_check() -> None:
    client = TestClient(app)
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["database"]["status"] == "connected"


def test_student_registration_validation() -> None:
    client = TestClient(app)
    bad_payload = {
        "full_name": "1",
        "phone_number": "123",
        "class_level": 13,
        "location": " ",
    }
    response = client.post("/api/v1/students/register", json=bad_payload)
    assert response.status_code == 422


def test_student_registration_duplicate_and_admin_dashboard() -> None:
    _cleanup_test_students()
    client = TestClient(app)
    settings = get_settings()

    try:
        # 1. Admin routes reject unauthenticated requests
        assert client.get("/api/v1/admin/dashboard").status_code == 401
        assert client.get("/api/v1/admin/students").status_code == 401
        assert (
            client.get(
                "/api/v1/admin/dashboard",
                headers={"Authorization": "Bearer invalid.token.value"},
            ).status_code
            == 401
        )

        # 2. Register students across different classes
        r1 = client.post(
            "/api/v1/students/register",
            json={
                "full_name": "Aarav Test Dino",
                "phone_number": "+91 99000 11101",
                "class_level": 3,
                "location": "Bengaluru",
                "passcode": "Dino1234",
            },
        )
        assert r1.status_code == 201
        data1 = r1.json()
        assert data1["class_level"] == 3
        assert data1["class_label"] == "Class 3"
        assert "students" not in data1

        # 3. Duplicate phone number (even with different formatting) is rejected
        dup = client.post(
            "/api/v1/students/register",
            json={
                "full_name": "Duplicate Phone Student",
                "phone_number": "+919900011101",
                "class_level": 4,
                "location": "Chennai",
                "passcode": "Dino1234",
            },
        )
        assert dup.status_code == 409

        r2 = client.post(
            "/api/v1/students/register",
            json={
                "full_name": "Meera Test Dino",
                "phone_number": "+919900011102",
                "class_level": 11,
                "location": "Pune",
                "passcode": "Dino1234",
            },
        )
        assert r2.status_code == 201

        r3 = client.post(
            "/api/v1/students/register",
            json={
                "full_name": "Kabir Test Dino",
                "phone_number": "9900011103",
                "class_level": 3,
                "location": "Hyderabad",
                "passcode": "Dino1234",
            },
        )
        assert r3.status_code == 201

        # 4. Admin login fails with wrong password and succeeds with configured password
        bad_login = client.post(
            "/api/v1/admin/login",
            json={"username": settings.ADMIN_USERNAME, "password": "wrong-password"},
        )
        assert bad_login.status_code == 401

        login = client.post(
            "/api/v1/admin/login",
            json={
                "username": settings.ADMIN_USERNAME,
                "password": settings.ADMIN_PASSWORD,
            },
        )
        assert login.status_code == 200
        token = login.json()["access_token"]
        auth_headers = {"Authorization": f"Bearer {token}"}

        # 5. Admin dashboard returns all 12 class groups and counts
        dash = client.get("/api/v1/admin/dashboard", headers=auth_headers)
        assert dash.status_code == 200
        dash_data = dash.json()
        assert dash_data["total_students"] >= 3
        assert dash_data["today_registrations"] >= 3
        assert isinstance(dash_data["active_students_count"], int)
        assert isinstance(dash_data["total_pdfs"], int)
        assert isinstance(dash_data["published_notes"], int)
        assert isinstance(dash_data["recent_game_scores"], list)
        assert len(dash_data["class_counts"]) == 12
        assert [c["label"] for c in dash_data["class_counts"]] == [
            f"Class {i}" for i in range(1, 13)
        ]
        assert len(dash_data["class_groups"]) == 12

        class3_group = next(
            g for g in dash_data["class_groups"] if g["class_level"] == 3
        )
        class3_phones = {s["phone_number"] for s in class3_group["students"]}
        assert "+919900011101" in class3_phones
        assert "9900011103" in class3_phones

        # 6. Filter by class_level
        filtered_class = client.get(
            "/api/v1/admin/dashboard",
            params={"class_level": 11},
            headers=auth_headers,
        )
        assert filtered_class.status_code == 200
        fc_data = filtered_class.json()
        assert len(fc_data["class_groups"]) == 1
        assert fc_data["class_groups"][0]["class_level"] == 11
        assert any(
            s["phone_number"] == "+919900011102" for s in fc_data["students"]
        )

        # 7. Search by name and by phone number
        by_name = client.get(
            "/api/v1/admin/dashboard",
            params={"search": "Meera Test"},
            headers=auth_headers,
        )
        assert by_name.status_code == 200
        assert any(
            s["full_name"] == "Meera Test Dino" for s in by_name.json()["students"]
        )

        by_phone = client.get(
            "/api/v1/admin/dashboard",
            params={"search": "9900011103"},
            headers=auth_headers,
        )
        assert by_phone.status_code == 200
        assert any(
            s["phone_number"] == "9900011103" for s in by_phone.json()["students"]
        )
    finally:
        _cleanup_test_students()
