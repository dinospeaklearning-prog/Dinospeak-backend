import json

from fastapi.testclient import TestClient
import httpx2
from sqlalchemy import delete

from app.core.config import Settings
from app.db.session import SessionLocal
from app.main import app
from app.models.student import Student
from app.services.speaking_ai import (
    CONVERSATION_SCENARIOS,
    generate_conversation_turn,
)

TEST_PHONE = "9555000005"


def _cleanup_test_student() -> None:
    with SessionLocal() as db:
        db.execute(delete(Student).where(Student.phone_number == TEST_PHONE))
        db.commit()


def test_phase4_speaking_pronunciation_listening_conversation_and_tracking() -> None:
    _cleanup_test_student()
    client = TestClient(app)

    try:
        assert client.get("/api/v1/student/speaking/overview").status_code == 401

        assert (
            client.post(
                "/api/v1/students/register",
                json={
                    "full_name": "Pytest Speaker",
                    "phone_number": TEST_PHONE,
                    "class_level": 5,
                    "location": "Pune",
                    "passcode": "Dino1234",
                },
            ).status_code
            == 201
        )
        tok = client.post(
            "/api/v1/student/access",
            json={"phone_number": TEST_PHONE, "passcode": "Dino1234", "class_level": 5},
        ).json()["access_token"]
        hdr = {"Authorization": f"Bearer {tok}"}

        ov = client.get("/api/v1/student/speaking/overview", headers=hdr)
        assert ov.status_code == 200
        ov_data = ov.json()
        assert ov_data["total_sessions"] == 0
        assert len(ov_data["pronunciation_prompts"]) >= 1
        assert len(ov_data["listening_exercises"]) >= 1
        assert len(ov_data["conversation_scenarios"]) >= 1
        for ex in ov_data["listening_exercises"]:
            assert "correct_option_index" not in ex

        prompt = ov_data["pronunciation_prompts"][0]
        # 1. Pronunciation evaluation (voice accurate)
        p_res = client.post(
            "/api/v1/student/speaking/pronunciation/evaluate",
            json={
                "prompt_id": prompt["id"],
                "spoken_text": prompt["target_text"],
                "input_mode": "voice",
            },
            headers=hdr,
        )
        assert p_res.status_code == 200
        p_data = p_res.json()
        assert p_data["accuracy_score"] == 100
        assert p_data["stars_earned"] == 3
        assert p_data["words_to_practice"] == []

        # 2. Pronunciation partial text fallback
        p_partial = client.post(
            "/api/v1/student/speaking/pronunciation/evaluate",
            json={
                "prompt_id": prompt["id"],
                "spoken_text": "Excuse me please",
                "input_mode": "text",
            },
            headers=hdr,
        )
        assert p_partial.status_code == 200
        assert len(p_partial.json()["words_to_practice"]) >= 1

        # 3. Listening comprehension (spoken/typed answer)
        ex = ov_data["listening_exercises"][0]
        l_res = client.post(
            "/api/v1/student/speaking/listening/submit",
            json={
                "exercise_id": ex["id"],
                "spoken_answer": "Warm sunlight heats the river water",
                "input_mode": "voice",
            },
            headers=hdr,
        )
        assert l_res.status_code == 200
        assert l_res.json()["is_correct"] is True
        assert l_res.json()["stars_earned"] >= 2

        # 4. Interactive AI conversation
        sc = ov_data["conversation_scenarios"][0]
        hist = client.get(f"/api/v1/student/speaking/conversation/{sc['id']}", headers=hdr)
        assert hist.status_code == 200
        assert len(hist.json()["messages"]) == 1

        turn = client.post(
            "/api/v1/student/speaking/conversation/turn",
            json={
                "scenario_id": sc["id"],
                "message_text": "I love reading science books because they explain nature.",
                "input_mode": "text",
            },
            headers=hdr,
        )
        assert turn.status_code == 200
        t_data = turn.json()
        assert t_data["clarity_score"] >= 70
        assert t_data["dino_message"]["role"] == "assistant"
        assert t_data["dino_message"]["correction_tip"]

        # 5. Performance tracking updated in DB
        ov_after = client.get("/api/v1/student/speaking/overview", headers=hdr).json()
        assert ov_after["total_sessions"] == 4
        assert ov_after["total_stars"] >= 6
        assert len(ov_after["recent_attempts"]) == 4

        # Reset conversation
        assert (
            client.delete(
                f"/api/v1/student/speaking/conversation/{sc['id']}", headers=hdr
            ).status_code
            == 204
        )
    finally:
        _cleanup_test_student()


def test_phase4_speaking_gemini_and_fallback(monkeypatch) -> None:
    from types import SimpleNamespace
    from google import genai

    scenario = CONVERSATION_SCENARIOS[0]
    payload = {
        "dino_reply": "That is awesome! What book are you reading this week?",
        "gentle_tip": "Great complete sentence! Keep speaking clearly.",
        "clarity_score": 95,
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
    turn, engine = generate_conversation_turn(
        scenario=scenario,
        student_message="I enjoy reading dinosaur stories.",
        turn_index=0,
        class_level=5,
        recent_history=[],
        settings=Settings(GEMINI_API_KEY="test-key", GEMINI_MODEL="gemini-3.8-flash"),
    )
    assert engine == "gemini:gemini-3.8-flash"
    assert turn.clarity_score == 95

    class FailClient:
        def __init__(self, *, api_key: str, http_options=None):
            self.models = SimpleNamespace(
                generate_content=lambda **kw: (_ for _ in ()).throw(TimeoutError("timeout"))
            )

    monkeypatch.setattr(genai, "Client", FailClient)
    fb_turn, fb_engine = generate_conversation_turn(
        scenario=scenario,
        student_message="I enjoy reading dinosaur stories.",
        turn_index=0,
        class_level=5,
        recent_history=[],
        settings=Settings(GEMINI_API_KEY="test-key", GEMINI_MODEL="gemini-3.8-flash"),
    )
    assert fb_engine == "dinospeak-conversation-v1"
    assert fb_turn.clarity_score >= 60
