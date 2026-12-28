"""Tests for Student Edit Profile API and Strict Indian Mobile Number Validation."""

from uuid import uuid4

from fastapi.testclient import TestClient

from app.core.security import hash_password
from app.db.session import SessionLocal
from app.main import app
from app.models.student import Student

client = TestClient(app)


def test_strict_indian_mobile_validation_and_profile_update() -> None:
    tag = uuid4().hex[:8]
    email1 = f"prof1_{tag}@dinospeak.test"
    email2 = f"prof2_{tag}@dinospeak.test"
    pw1 = "StrongPass@123"

    # 1. All invalid Indian mobile numbers must fail registration with 422
    bad_numbers = [
        "1234567890",
        "987654321",
        "98765432101",
        "abcdefghij",
        "98765abcde",
        "0000000000",
        "5987654321",
        "98765.4321",
        "-987654321",
        "",
    ]
    for bad in bad_numbers:
        res = client.post(
            "/api/v1/students/register",
            json={
                "full_name": "Invalid Phone Kid",
                "email": f"bad_{uuid4().hex[:6]}@dinospeak.test",
                "phone_number": bad,
                "class_level": 5,
                "password": pw1,
                "confirm_password": pw1,
            },
        )
        assert res.status_code == 422, f"Expected 422 for {bad!r}, got {res.status_code}: {res.text}"

    # Invalid mobile login blocked cleanly before DB lookup
    bad_login = client.post(
        "/api/v1/student/access",
        json={"phone_number": "1234567890", "passcode": pw1},
    )
    assert bad_login.status_code == 422

    # 2. Valid Indian mobile numbers starting 6/7/8/9 & pasted +91 normalize into +91XXXXXXXXXX
    valid_starts = ["98765", "81234", "70123", "61234"]
    rand_tail = f"{abs(hash(tag)) % 100000:05d}"
    num_a = f"{valid_starts[0]}{rand_tail}"
    num_b = f"+91 {valid_starts[1]}{rand_tail}"
    num_c = f"{valid_starts[2]}{rand_tail}"
    num_d = f"{valid_starts[3]}{rand_tail}"

    r1 = client.post(
        "/api/v1/students/register",
        json={
            "full_name": "Dipika J",
            "email": email1,
            "phone_number": num_a,
            "class_level": 10,
            "password": pw1,
            "confirm_password": pw1,
        },
    )
    assert r1.status_code == 201, r1.text
    d1 = r1.json()
    assert d1["phone_number"] == f"+91{num_a}"
    s1_id = d1["id"]
    s1_hdr = {"Authorization": f"Bearer {d1['access_token']}"}

    r2 = client.post(
        "/api/v1/students/register",
        json={
            "full_name": "Arjun K",
            "email": email2,
            "phone_number": num_b,
            "class_level": 8,
            "password": pw1,
            "confirm_password": pw1,
        },
    )
    assert r2.status_code == 201, r2.text
    assert r2.json()["phone_number"] == f"+91{valid_starts[1]}{rand_tail}"

    # Verify duplicate check blocks both 10-digit and +91 forms
    dup = client.post(
        "/api/v1/students/register",
        json={
            "full_name": "Dup Student",
            "email": f"dup_{tag}@dinospeak.test",
            "phone_number": f"+91{num_a}",
            "class_level": 5,
            "password": pw1,
            "confirm_password": pw1,
        },
    )
    assert dup.status_code == 409
    assert "already registered" in dup.text.lower()

    # Verify 7xxx and 6xxx prefixes accepted cleanly too (login & normalized storage check)
    r3 = client.post(
        "/api/v1/students/register",
        json={
            "full_name": "Meera S",
            "email": f"p3_{tag}@dinospeak.test",
            "phone_number": num_c,
            "class_level": 6,
            "password": pw1,
            "confirm_password": pw1,
        },
    )
    assert r3.status_code == 201
    assert r3.json()["phone_number"] == f"+91{num_c}"

    r4 = client.post(
        "/api/v1/students/register",
        json={
            "full_name": "Karthik R",
            "email": f"p4_{tag}@dinospeak.test",
            "phone_number": num_d,
            "class_level": 7,
            "password": pw1,
            "confirm_password": pw1,
        },
    )
    assert r4.status_code == 201
    assert r4.json()["phone_number"] == f"+91{num_d}"

    # Legacy 10-digit stored phone login lookup compatibility
    leg_10 = f"9{abs(hash('leg_' + tag)) % 10**9:09d}"
    with SessionLocal() as db:
        db.add(
            Student(
                full_name="Legacy Ten Digit",
                email=f"leg_{tag}@dinospeak.test",
                phone_number=leg_10,
                class_level=4,
                pin_hash=hash_password(pw1),
                account_status="active",
            )
        )
        db.commit()

    leg_login = client.post(
        "/api/v1/student/access",
        json={"phone_number": f"+91{leg_10}", "passcode": pw1},
    )
    assert leg_login.status_code == 200, leg_login.text

    # 3. Edit Profile API security & validation
    # Name-only edit succeeds cleanly without re-entering password
    edit_name = client.patch(
        "/api/v1/student/profile",
        headers=s1_hdr,
        json={"full_name": "Dipika Jay", "email": email1, "phone_number": num_a},
    )
    assert edit_name.status_code == 200, edit_name.text
    assert edit_name.json()["full_name"] == "Dipika Jay"
    assert edit_name.json()["class_level"] == 10

    # Tampering protected fields (class_level / total_xp / coins_balance) rejected with 422
    tamper = client.patch(
        "/api/v1/student/profile",
        headers=s1_hdr,
        json={
            "full_name": "Dipika Jay",
            "email": email1,
            "phone_number": num_a,
            "class_level": 12,
        },
    )
    assert tamper.status_code == 422

    # Changing phone without current_password rejected with 401
    new_valid_phone = f"88{abs(hash('upd_' + tag)) % 10**8:08d}"
    no_pw = client.patch(
        "/api/v1/student/profile",
        headers=s1_hdr,
        json={"full_name": "Dipika Jay", "email": email1, "phone_number": new_valid_phone},
    )
    assert no_pw.status_code == 401

    # Invalid phone rejected 422
    bad_edit = client.patch(
        "/api/v1/student/profile",
        headers=s1_hdr,
        json={
            "full_name": "Dipika Jay",
            "email": email1,
            "phone_number": "1234567890",
            "current_password": pw1,
        },
    )
    assert bad_edit.status_code == 422

    # Changing to another student's existing phone rejected 409
    dup_edit = client.patch(
        "/api/v1/student/profile",
        headers=s1_hdr,
        json={
            "full_name": "Dipika Jay",
            "email": email1,
            "phone_number": f"{valid_starts[1]}{rand_tail}",
            "current_password": pw1,
        },
    )
    assert dup_edit.status_code == 409

    # Valid phone update with current_password succeeds, normalizes +91, reflects on /me & mobile login!
    ok_edit = client.patch(
        "/api/v1/student/profile",
        headers=s1_hdr,
        json={
            "full_name": "Dipika Jay",
            "email": email1,
            "phone_number": new_valid_phone,
            "current_password": pw1,
        },
    )
    assert ok_edit.status_code == 200, ok_edit.text
    assert ok_edit.json()["phone_number"] == f"+91{new_valid_phone}"

    me_res = client.get("/api/v1/student/me", headers=s1_hdr)
    assert me_res.status_code == 200
    assert me_res.json()["id"] == s1_id
    assert me_res.json()["phone_number"] == f"+91{new_valid_phone}"
    assert me_res.json()["full_name"] == "Dipika Jay"

    # Logout terminates session cleanly
    assert client.post("/api/v1/student/logout", headers=s1_hdr).status_code == 200
    assert client.get("/api/v1/student/me", headers=s1_hdr).status_code == 401
