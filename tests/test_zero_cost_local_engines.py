"""Zero-cost local engine tests (100% free of Gemini and paid APIs)."""

from fastapi.testclient import TestClient
from sqlalchemy import delete

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.main import app
from app.models.student import Student
from app.services.learning_ai import generate_learning_topic_package
from app.services.speaking_ai import (
    CONVERSATION_SCENARIOS,
    evaluate_pronunciation_with_ai,
    generate_conversation_turn,
)

TEST_EMAIL = "zero.cost.tester@example.com"


def _cleanup() -> None:
    with SessionLocal() as db:
        db.execute(delete(Student).where(Student.email == TEST_EMAIL))
        db.commit()


def test_admin_ai_status_reports_zero_cost_local_engine() -> None:
    settings = get_settings()
    with TestClient(app) as client:
        login = client.post(
            "/api/v1/admin/login",
            json={"username": settings.ADMIN_USERNAME, "password": settings.ADMIN_PASSWORD},
        )
        assert login.status_code == 200
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

        st = client.get("/api/v1/admin/ai-status", headers=headers)
        assert st.status_code == 200
        body = st.json()
        assert body["gemini_configured"] is False
        assert body["fallback_active"] is True
        assert body["ai_status"] == "local_fallback_active"
        assert "free" in body["ai_status_detail"].lower()

        ver = client.post("/api/v1/admin/ai-status/verify", headers=headers)
        assert ver.status_code == 200
        assert ver.json()["gemini_configured"] is False


def test_all_educational_engines_run_locally_without_external_apis() -> None:
    settings = get_settings()
    pkg, eng = generate_learning_topic_package(
        source_text="Nouns name people, places, animals, and things. Example: Dino runs fast.",
        topic_title="Nouns",
        subject_name="English",
        chapter_title="Parts of Speech",
        class_level=4,
        settings=settings,
    )
    assert eng == "dinospeak-learning-v1"
    assert len(pkg.quiz_questions) >= 1

    pron, pron_eng = evaluate_pronunciation_with_ai(
        "Good morning friend",
        "Good morning friend",
        class_level=4,
        settings=settings,
    )
    assert pron_eng == "dinospeak-speaking-v1"
    assert pron["accuracy_score"] == 100

    turn, conv_eng = generate_conversation_turn(
        scenario=CONVERSATION_SCENARIOS[0],
        student_message="Hello! i like reading books at school?",
        turn_index=0,
        class_level=5,
        recent_history=[],
        settings=settings,
    )
    assert conv_eng == "dinospeak-conversation-v1"
    assert "Hello" in turn.dino_reply or "question" in turn.dino_reply.lower()
    assert turn.clarity_score >= 50
