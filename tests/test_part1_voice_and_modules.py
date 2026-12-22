from types import SimpleNamespace

from fastapi.testclient import TestClient
from sqlalchemy import delete

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.main import app
from app.models.student import Student
from app.services import gemini_client
from app.services.gemini_client import clear_gemini_runtime_state
from app.services.tts_service import _normalize_rate, _shape_teacher_text

TEST_PHONES = ("+919666001102", "+919666001105", "+919666001111")


def _cleanup() -> None:
    clear_gemini_runtime_state()
    with SessionLocal() as db:
        db.execute(delete(Student).where(Student.phone_number.in_(TEST_PHONES)))
        db.commit()


def _register_class_student(client: TestClient, idx: int, cls: int, phone: str) -> dict[str, str]:
    res = client.post(
        "/api/v1/students/register",
        json={
            "full_name": f"Part1 Learner C{cls}",
            "email": f"part1.c{cls}.{idx}@example.com",
            "phone_number": phone,
            "class_level": cls,
            "password": "VoicePass@123",
            "confirm_password": "VoicePass@123",
        },
    )
    assert res.status_code == 201
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_tts_calm_teacher_pacing_and_punctuation() -> None:
    assert _normalize_rate("normal") == "-10%"
    assert _normalize_rate("slow") == "-28%"
    assert _normalize_rate(0.75) == "-28%"
    shaped = _shape_teacher_text("Meet at 8:30 a.m. — bring notebooks... e.g. blue pens.")
    assert "A M" in shaped
    assert "for example" in shaped
    assert "..." not in shaped


def test_part1_class_differentiation_honest_pronunciation_speaking_and_listening() -> None:
    _cleanup()
    client = TestClient(app)

    try:
        h_c2 = _register_class_student(client, 1, 2, TEST_PHONES[0])
        h_c5 = _register_class_student(client, 2, 5, TEST_PHONES[1])
        h_c11 = _register_class_student(client, 3, 11, TEST_PHONES[2])

        # 1. Speaking Practice: distinct class-adapted content across bands (C2 vs C5 vs C11)
        sp_c2 = client.get("/api/v1/student/modules/speaking/rounds/1", headers=h_c2).json()
        sp_c5 = client.get("/api/v1/student/modules/speaking/rounds/1", headers=h_c5).json()
        sp_c11 = client.get("/api/v1/student/modules/speaking/rounds/1", headers=h_c11).json()
        assert len(sp_c2["content"]["items"]) == 5
        assert len(sp_c5["content"]["items"]) == 5
        assert len(sp_c11["content"]["items"]) == 5
        assert sp_c2["content"]["items"][0]["prompt"] != sp_c11["content"]["items"][0]["prompt"]
        assert sp_c2["content"]["items"][0]["instruction"] != sp_c11["content"]["items"][0]["instruction"]

        # Diverse valid answer acceptance (different words from example still pass cleanly)
        diverse_eval = client.post(
            "/api/v1/student/modules/speaking/evaluate-answer",
            headers=h_c2,
            json={
                "round_number": 1,
                "question_index": 0,
                "spoken_text": "After getting out of bed I drink warm water and comb my hair.",
                "prompt_text": sp_c2["content"]["items"][0]["prompt"],
                "example_sentence": sp_c2["content"]["items"][0]["example_sentence"],
                "keywords": sp_c2["content"]["items"][0]["keywords"],
                "language": "en",
            },
        )
        assert diverse_eval.status_code == 200
        assert diverse_eval.json()["accepted"] is True
        assert diverse_eval.json()["score_percent"] >= 60

        # 2. Pronunciation Practice: class differentiation + NEVER pass audio-only without recognized word
        pr_c2 = client.get("/api/v1/student/modules/pronunciation/rounds/1", headers=h_c2).json()
        pr_c11 = client.get("/api/v1/student/modules/pronunciation/rounds/1", headers=h_c11).json()
        assert pr_c2["content"]["items"][0]["word"] == "Happy"
        assert "·" in pr_c2["content"]["items"][0]["syllables"]
        assert pr_c2["content"]["items"][0]["word"] != pr_c11["content"]["items"][0]["word"]

        # Audio recording alone without recognized speech MUST return matched=False
        audio_only_eval = client.post(
            "/api/v1/student/modules/pronunciation/evaluate-word",
            headers=h_c2,
            json={
                "round_number": 1,
                "word_index": 0,
                "target_word": "Happy",
                "recognized_word": "",
                "has_audio_recording": True,
                "language": "en",
            },
        )
        assert audio_only_eval.status_code == 200
        assert audio_only_eval.json()["matched"] is False
        assert audio_only_eval.json()["match_status"] == "audio_only"

        # Mismatch displays recognized word honestly ("Apple" instead of "Happy")
        apple_eval = client.post(
            "/api/v1/student/modules/pronunciation/evaluate-word",
            headers=h_c2,
            json={
                "round_number": 1,
                "word_index": 0,
                "target_word": "Happy",
                "recognized_word": "Apple",
                "has_audio_recording": True,
                "language": "en",
            },
        )
        assert apple_eval.status_code == 200
        assert apple_eval.json()["matched"] is False
        assert apple_eval.json()["recognized_word"] == "Apple"
        assert apple_eval.json()["match_status"] == "mismatch"

        # Empty/silent round submission awards zero score and cannot pass
        silent_submit = client.post(
            "/api/v1/student/modules/pronunciation/rounds/1/submit",
            headers=h_c2,
            json={"answers": ["" for _ in pr_c2["content"]["items"]]},
        )
        assert silent_submit.status_code == 200
        assert silent_submit.json()["passed"] is False
        assert silent_submit.json()["score_percent"] == 0
        assert silent_submit.json()["xp_earned"] == 0

        # 3. Listening Exercises: 5 questions, picture emojis for Class 1-3, distinct stories per band
        ls_c2 = client.get("/api/v1/student/modules/listening/rounds/1", headers=h_c2).json()
        ls_c5 = client.get("/api/v1/student/modules/listening/rounds/1", headers=h_c5).json()
        ls_c11 = client.get("/api/v1/student/modules/listening/rounds/1", headers=h_c11).json()
        assert len(ls_c2["content"]["items"]) == 5
        assert len(ls_c5["content"]["items"]) == 5
        assert len(ls_c11["content"]["items"]) == 5
        assert ls_c2["content"]["story"] != ls_c5["content"]["story"]
        assert ls_c5["content"]["story"] != ls_c11["content"]["story"]
        assert "option_emojis" in ls_c2["content"]["items"][0]
        assert len(ls_c2["content"]["items"][0]["option_emojis"]) == 4
    finally:
        _cleanup()


def test_audio_transcription_fallback_endpoint(monkeypatch) -> None:
    _cleanup()
    client = TestClient(app)

    try:
        # Unauthenticated blocked
        assert client.post(
            "/api/v1/student/modules/transcribe-audio",
            files={"file": ("voice.webm", b"0" * 2000, "audio/webm")},
        ).status_code == 401

        hdr = _register_class_student(client, 9, 5, TEST_PHONES[1])

        # Silent / tiny audio detected cleanly
        res_silent = client.post(
            "/api/v1/student/modules/transcribe-audio",
            headers=hdr,
            files={"file": ("silent.webm", b"123", "audio/webm")},
        )
        assert res_silent.status_code == 200
        assert res_silent.json()["status"] == "silent"
        assert res_silent.json()["transcript"] == ""

        # Missing API key returns child-friendly unavailable message without fake text
        monkeypatch.setenv("GEMINI_API_KEY", "")
        get_settings.cache_clear()
        res_off = client.post(
            "/api/v1/student/modules/transcribe-audio",
            headers=hdr,
            files={"file": ("voice.webm", b"WEBM_OFF" + b"\x00" * 2048, "audio/webm")},
        )
        assert res_off.status_code == 200
        assert res_off.json()["status"] == "unavailable"
        assert res_off.json()["error_code"] == "missing_api_key"
        assert res_off.json()["transcript"] == ""
        assert "offline" not in res_off.json()["message"].lower()

        # Verify different spoken words return distinct verbatim transcripts and never expected answers
        spoken_map = {
            b"WEBM_ARTICULATE": '{"transcript": "Articulate", "audible": true}',
            b"WEBM_APPLE": '{"transcript": "Apple", "audible": true}',
            b"WEBM_SENTENCE": '{"transcript": "I wake up early and brush my teeth", "audible": true}',
        }

        class SttClient:
            def __init__(self, *, api_key: str, http_options=None):
                self.models = self

            def generate_content(self, *, model: str, contents, config=None):
                blob_bytes = b""
                for item in contents:
                    data_bytes = getattr(getattr(item, "inline_data", None), "data", None)
                    if data_bytes:
                        blob_bytes = data_bytes
                        break
                raw = '{"transcript": "I wake up early and brush my teeth", "audible": true}'
                for prefix, payload_json in spoken_map.items():
                    if blob_bytes.startswith(prefix):
                        raw = payload_json
                        break
                return SimpleNamespace(
                    text=raw,
                    candidates=[
                        SimpleNamespace(
                            finish_reason="STOP",
                            content=SimpleNamespace(parts=[SimpleNamespace(text=raw, thought=False)]),
                        )
                    ],
                    prompt_feedback=None,
                )

        monkeypatch.setattr(gemini_client.genai, "Client", SttClient)
        monkeypatch.setenv("GEMINI_API_KEY", "synthetic-mock-gemini-key")
        monkeypatch.setenv("GEMINI_MODEL", "gemini-2.5-flash")
        get_settings.cache_clear()

        res_art = client.post(
            "/api/v1/student/modules/transcribe-audio",
            headers=hdr,
            files={"file": ("voice.webm", b"WEBM_ARTICULATE" + b"\x00" * 2048, "audio/webm")},
        )
        assert res_art.status_code == 200
        assert res_art.json()["status"] == "ok"
        assert res_art.json()["transcript"] == "Articulate"

        res_app = client.post(
            "/api/v1/student/modules/transcribe-audio",
            headers=hdr,
            files={"file": ("voice.mp4", b"WEBM_APPLE" + b"\x00" * 2048, "audio/mp4")},
        )
        assert res_app.status_code == 200
        assert res_app.json()["status"] == "ok"
        assert res_app.json()["transcript"] == "Apple"

        res_ok = client.post(
            "/api/v1/student/modules/transcribe-audio",
            headers=hdr,
            files={"file": ("voice.webm", b"WEBM_SENTENCE" + b"\x00" * 2048, "audio/webm")},
        )
        assert res_ok.status_code == 200
        assert res_ok.json()["status"] == "ok"
        assert res_ok.json()["audible"] is True
        assert res_ok.json()["transcript"] == "I wake up early and brush my teeth"

        # Verify quota exhaustion maps cleanly to quota_exceeded without fake text
        class QuotaSttClient:
            def __init__(self, *, api_key: str, http_options=None):
                self.models = self

            def generate_content(self, *, model: str, contents, config=None):
                raise gemini_client.genai_errors.APIError(
                    429,
                    {"error": {"message": "RESOURCE_EXHAUSTED quota exceeded", "status": "RESOURCE_EXHAUSTED"}},
                )

        monkeypatch.setattr(gemini_client.genai, "Client", QuotaSttClient)
        gemini_client.clear_gemini_runtime_state()
        res_quota = client.post(
            "/api/v1/student/modules/transcribe-audio",
            headers=hdr,
            files={"file": ("voice.webm", b"WEBM_QUOTA" + b"\x00" * 2048, "audio/webm")},
        )
        assert res_quota.status_code == 200
        assert res_quota.json()["status"] == "quota_exceeded"
        assert res_quota.json()["transcript"] == ""

        # Verify silent 16kHz PCM16 WAV returns silent_audio immediately
        import io as _io
        import wave as _wave

        wav_buf = _io.BytesIO()
        with _wave.open(wav_buf, "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(16000)
            wf.writeframes(b"\x00\x00" * 8000)
        res_wav_silent = client.post(
            "/api/v1/student/modules/transcribe-audio",
            headers=hdr,
            files={"file": ("silent.wav", wav_buf.getvalue(), "audio/wav")},
        )
        assert res_wav_silent.status_code == 200
        assert res_wav_silent.json()["status"] == "silent"
        assert res_wav_silent.json()["error_code"] == "silent_audio"
        assert res_wav_silent.json()["transcript"] == ""

        # Verify keyless Vosk fallback runs when GEMINI_API_KEY is empty and audio is audible WAV
        from app.services import module_rounds_service as mrs

        tone_buf = _io.BytesIO()
        with _wave.open(tone_buf, "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(16000)
            wf.writeframes((b"\x00\x10" * 4000))

        class FakeVoskModel:
            pass

        class FakeKaldiRecognizer:
            def __init__(self, model, rate):
                self.rate = rate

            def AcceptWaveform(self, chunk):
                return True

            def FinalResult(self):
                return '{"text": "i go to school every morning"}'

        monkeypatch.setenv("GEMINI_API_KEY", "")
        get_settings.cache_clear()
        monkeypatch.setattr(mrs, "_ensure_vosk_model", lambda: FakeVoskModel())
        import vosk as _vosk

        monkeypatch.setattr(_vosk, "KaldiRecognizer", FakeKaldiRecognizer)
        res_vosk = client.post(
            "/api/v1/student/modules/transcribe-audio",
            headers=hdr,
            files={"file": ("voice.wav", tone_buf.getvalue(), "audio/wav")},
        )
        assert res_vosk.status_code == 200
        assert res_vosk.json()["status"] == "ok"
        assert res_vosk.json()["transcript"] == "i go to school every morning"
        assert res_vosk.json()["engine_source"].startswith("vosk-stt:")

        # Verify warmup endpoint requires student auth and responds cleanly
        assert client.get("/api/v1/student/modules/stt-warmup").status_code == 401
        res_warm = client.get("/api/v1/student/modules/stt-warmup", headers=hdr)
        assert res_warm.status_code == 200
        assert res_warm.json()["ready"] is True
    finally:
        monkeypatch.setenv("GEMINI_API_KEY", "")
        get_settings.cache_clear()
        _cleanup()
