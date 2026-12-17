import json
from pathlib import Path

from fastapi.testclient import TestClient
import httpx2
from sqlalchemy import delete

from app.core.config import Settings, get_settings
from app.db.session import SessionLocal
from app.main import app
from app.models.student import Student
from app.models.study import StudyMaterial, Subject
from app.services.learning_ai import generate_learning_topic_package
from tests.test_phase2_study_notes import build_valid_pdf_bytes

TEST_PHONES = ["9666000004", "9666000008", "9666000011"]
TEST_PREFIX = "__Pytest_Phase3_"


def _cleanup_phase3_test_data() -> None:
    settings = get_settings()
    upload_dir = Path(settings.UPLOAD_DIR)
    with SessionLocal() as db:
        materials = db.execute(
            StudyMaterial.__table__.select().where(
                StudyMaterial.title.like(f"{TEST_PREFIX}%")
            )
        ).all()
        for row in materials:
            path = upload_dir / row.stored_filename
            if path.exists():
                path.unlink(missing_ok=True)
        db.execute(delete(Subject).where(Subject.name.like(f"{TEST_PREFIX}%")))
        db.execute(delete(Student).where(Student.phone_number.in_(TEST_PHONES)))
        db.commit()


def test_phase3_text_and_pdf_topics_quiz_scoring_and_grade_restrictions() -> None:
    _cleanup_phase3_test_data()
    client = TestClient(app)
    settings = get_settings()

    try:
        for name, phone, lvl in (
            ("Pytest G4", "9666000004", 4),
            ("Pytest G8", "9666000008", 8),
            ("Pytest G11", "9666000011", 11),
        ):
            assert (
                client.post(
                    "/api/v1/students/register",
                    json={
                        "full_name": name,
                        "phone_number": phone,
                        "class_level": lvl,
                        "location": "Bengaluru",
                        "passcode": "Dino1234",
                    },
                ).status_code
                == 201
            )

        admin_tok = client.post(
            "/api/v1/admin/login",
            json={
                "username": settings.ADMIN_USERNAME,
                "password": settings.ADMIN_PASSWORD,
            },
        ).json()["access_token"]
        admin_hdr = {"Authorization": f"Bearer {admin_tok}"}

        subj_res = client.post(
            "/api/v1/admin/subjects",
            json={"class_level": 4, "name": f"{TEST_PREFIX}English"},
            headers=admin_hdr,
        )
        assert subj_res.status_code == 201
        subject_id = subj_res.json()["id"]

        chap_res = client.post(
            "/api/v1/admin/chapters",
            json={
                "subject_id": subject_id,
                "chapter_number": 1,
                "title": "Action Verbs",
            },
            headers=admin_hdr,
        )
        assert chap_res.status_code == 201
        chapter_id = chap_res.json()["id"]

        # Create text-based topic
        text_res = client.post(
            "/api/v1/admin/learning/topics/from-text",
            json={
                "class_level": 4,
                "subject_id": subject_id,
                "chapter_id": chapter_id,
                "title": "Action Verbs in Sentences",
                "source_text": (
                    "Verbs are action words that tell what a person or dinosaur does. "
                    "For example, 'Dino jumps over the log' uses the verb jumps. "
                    "Every complete sentence needs a verb to show action or being."
                ),
            },
            headers=admin_hdr,
        )
        assert text_res.status_code == 201
        text_topic = text_res.json()["topic"]
        text_topic_id = text_topic["id"]
        assert text_topic["source_type"] == "text"
        assert text_topic["is_published"] is False
        assert len(text_topic["examples"]) >= 1
        assert len(text_topic["practice_questions"]) >= 1
        assert len(text_topic["quiz_questions"]) >= 3

        # Upload PDF & create PDF-based topic
        pdf_bytes = build_valid_pdf_bytes(
            [
                "Helping Verbs",
                "Helping verbs work together with main verbs to show time.",
                "For example, 'is running' uses the helping verb is.",
            ]
        )
        mat_res = client.post(
            "/api/v1/admin/materials/upload",
            data={
                "class_level": "4",
                "subject_id": str(subject_id),
                "chapter_id": str(chapter_id),
                "title": f"{TEST_PREFIX}HelpingVerbsPDF",
            },
            files={"file": ("helping_verbs.pdf", pdf_bytes, "application/pdf")},
            headers=admin_hdr,
        )
        assert mat_res.status_code == 201
        pdf_topic_res = client.post(
            "/api/v1/admin/learning/topics/from-material",
            json={"material_id": mat_res.json()["id"], "title": "Helping Verbs PDF Lesson"},
            headers=admin_hdr,
        )
        assert pdf_topic_res.status_code == 201
        pdf_topic_id = pdf_topic_res.json()["topic"]["id"]
        assert pdf_topic_res.json()["topic"]["source_type"] == "pdf"
        assert pdf_topic_res.json()["topic"]["is_published"] is False

        # Student tokens
        g4_tok = client.post(
            "/api/v1/student/access",
            json={"phone_number": "9666000004", "passcode": "Dino1234", "class_level": 4},
        ).json()["access_token"]
        g8_tok = client.post(
            "/api/v1/student/access",
            json={"phone_number": "9666000008", "passcode": "Dino1234", "class_level": 8},
        ).json()["access_token"]
        g11_tok = client.post(
            "/api/v1/student/access",
            json={"phone_number": "9666000011", "passcode": "Dino1234", "class_level": 11},
        ).json()["access_token"]

        g4_hdr = {"Authorization": f"Bearer {g4_tok}"}
        g8_hdr = {"Authorization": f"Bearer {g8_tok}"}
        g11_hdr = {"Authorization": f"Bearer {g11_tok}"}

        # Grades 10-12 blocked from Grades 1-9 learning endpoint
        assert client.get("/api/v1/student/learning/dashboard", headers=g11_hdr).status_code == 403

        # Unpublished topics hidden from Class 4 student
        dash_before = client.get("/api/v1/student/learning/dashboard", headers=g4_hdr)
        assert dash_before.status_code == 200
        assert dash_before.json()["subjects"] == []
        assert client.get(f"/api/v1/student/learning/topics/{text_topic_id}", headers=g4_hdr).status_code == 404

        # Admin edits and publishes text topic (leaving PDF topic as draft)
        patch_res = client.patch(
            f"/api/v1/admin/learning/topics/{text_topic_id}",
            json={"title": "Fun Action Verbs", "color_theme": "sunny_amber"},
            headers=admin_hdr,
        )
        assert patch_res.status_code == 200
        assert patch_res.json()["title"] == "Fun Action Verbs"

        pub_res = client.post(
            f"/api/v1/admin/learning/topics/{text_topic_id}/publish",
            json={"publish": True},
            headers=admin_hdr,
        )
        assert pub_res.status_code == 200
        assert pub_res.json()["is_published"] is True

        # Class 4 sees published topic ONLY (not unpublished PDF topic)
        dash_after = client.get("/api/v1/student/learning/dashboard", headers=g4_hdr)
        assert dash_after.status_code == 200
        subjects = dash_after.json()["subjects"]
        assert len(subjects) == 1
        topic_ids = [t["id"] for c in subjects[0]["chapters"] for t in c["topics"]]
        assert text_topic_id in topic_ids
        assert pdf_topic_id not in topic_ids

        # Class 8 student cannot see Class 4 topic
        assert client.get(f"/api/v1/student/learning/topics/{text_topic_id}", headers=g8_hdr).status_code == 403

        # Topic detail must NOT expose correct_option_index
        detail_res = client.get(f"/api/v1/student/learning/topics/{text_topic_id}", headers=g4_hdr)
        assert detail_res.status_code == 200
        detail_json = detail_res.json()
        for q in detail_json["quiz_questions"]:
            assert "correct_option_index" not in q

        # Submit all correct answers using admin key and verify auto-scoring
        admin_correct_map = {
            q["id"]: q["correct_option_index"] for q in text_topic["quiz_questions"]
        }
        submit_res = client.post(
            f"/api/v1/student/learning/topics/{text_topic_id}/quiz/submit",
            json={
                "answers": [
                    {"question_id": q["id"], "selected_option_index": admin_correct_map[q["id"]]}
                    for q in detail_json["quiz_questions"]
                ]
            },
            headers=g4_hdr,
        )
        assert submit_res.status_code == 200
        sub_data = submit_res.json()
        assert sub_data["score_percent"] == 100
        assert sub_data["stars_earned"] == 3
        assert all(r["is_correct"] is True for r in sub_data["results"])

        # Dashboard updates stars & quiz count
        dash_scored = client.get("/api/v1/student/learning/dashboard", headers=g4_hdr).json()
        assert dash_scored["total_stars"] == 3
        assert dash_scored["completed_quizzes"] == 1
    finally:
        _cleanup_phase3_test_data()


def test_phase3_gemini_integration_and_fallback(monkeypatch) -> None:
    from types import SimpleNamespace
    from google import genai

    payload = {
        "title": "Friendly Fractions",
        "explanation": "A fraction shows equal parts of one whole pizza or pie.",
        "examples": ["Half of an apple is 1/2."],
        "practice_questions": [
            {
                "question": "If you cut a cake into 4 equal slices and eat 1, what fraction did you eat?",
                "hint": "1 slice out of 4 total slices.",
                "answer": "1/4",
            }
        ],
        "quiz_questions": [
            {
                "question_text": "What does a fraction show?",
                "options": [
                    "Equal parts of a whole",
                    "Only big numbers",
                    "Days in a year",
                    "Animal names",
                ],
                "correct_option_index": 0,
                "explanation": "Fractions represent equal parts of a whole.",
            }
        ],
        "color_theme": "sky_blue",
    }

    class OkClient:
        def __init__(self, *, api_key: str, http_options=None):
            self.models = SimpleNamespace(
                generate_content=lambda **kw: SimpleNamespace(
                    text=json.dumps(payload),
                    candidates=[
                        SimpleNamespace(
                            finish_reason="STOP",
                            content=SimpleNamespace(parts=[SimpleNamespace(thought=False, text=json.dumps(payload))]),
                        )
                    ],
                    prompt_feedback=None,
                )
            )

    monkeypatch.setattr(genai, "Client", OkClient)
    pkg, engine = generate_learning_topic_package(
        source_text="Fractions show equal parts of a whole.",
        topic_title="Fractions",
        subject_name="Math",
        chapter_title="Equal Parts",
        class_level=3,
        settings=Settings(GEMINI_API_KEY="test-key", GEMINI_MODEL="gemini-3.8-flash"),
    )
    assert engine == "gemini:gemini-3.8-flash"
    assert pkg.title == "Friendly Fractions"
    assert pkg.color_theme == "sky_blue"

    class FailClient:
        def __init__(self, *, api_key: str, http_options=None):
            self.models = SimpleNamespace(
                generate_content=lambda **kw: (_ for _ in ()).throw(TimeoutError("timeout"))
            )

    monkeypatch.setattr(genai, "Client", FailClient)
    fb_pkg, fb_engine = generate_learning_topic_package(
        source_text="Fractions show equal parts of a whole. For example, 1/2 is half of a pizza.",
        topic_title="Fractions",
        subject_name="Math",
        chapter_title="Equal Parts",
        class_level=3,
        settings=Settings(GEMINI_API_KEY="test-key", GEMINI_MODEL="gemini-3.8-flash"),
    )
    assert fb_engine == "dinospeak-learning-v1"
    assert len(fb_pkg.quiz_questions) == 3
    assert len(fb_pkg.practice_questions) >= 1
