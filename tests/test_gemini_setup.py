from pathlib import Path
from types import SimpleNamespace

from fastapi.testclient import TestClient
from google import genai
from google.genai import errors as genai_errors

from app.core.config import get_settings
from app.main import app
from app.services import gemini_client
from app.services.gemini_client import (
    AUTO_MODEL_SENTINEL,
    MIN_VERIFICATION_MAX_TOKENS,
    call_gemini_generate_content,
    list_gemini_models,
    rank_free_tier_models,
    verify_gemini_connection,
)
from scripts.setup_gemini import _upsert_env_preserve_all


def _sdk_model(
    name: str,
    display_name: str,
    actions: list[str],
    input_limit: int = 1_048_576,
    output_limit: int = 8192,
) -> SimpleNamespace:
    return SimpleNamespace(
        name=name,
        display_name=display_name,
        supported_actions=actions,
        input_token_limit=input_limit,
        output_token_limit=output_limit,
        thinking=True,
        description="",
    )


def _sdk_response(
    *,
    text: str | None = None,
    parts: list[SimpleNamespace] | None = None,
    finish_reason: str | None = "STOP",
    block_reason: str | None = None,
) -> SimpleNamespace:
    candidates = []
    if parts is not None or finish_reason is not None:
        candidates.append(
            SimpleNamespace(
                finish_reason=finish_reason,
                content=SimpleNamespace(parts=parts if parts is not None else []),
            )
        )
    return SimpleNamespace(
        text=text,
        candidates=candidates,
        prompt_feedback=(
            SimpleNamespace(block_reason=block_reason) if block_reason else None
        ),
    )


def test_list_models_and_free_tier_eligibility(monkeypatch) -> None:
    secret_key = "AIzaSySyntheticTestKeyValueDoNotLeak123"
    captured: dict = {}

    class FakeClient:
        def __init__(self, *, api_key: str, http_options=None):
            captured["api_key"] = api_key
            self.models = SimpleNamespace(
                list=lambda: [
                    _sdk_model("models/text-embedding-004", "Embedding", ["embedContent"]),
                    _sdk_model("models/gemini-2.0-flash", "Gemini 2.0 Flash", ["generateContent"]),
                    _sdk_model("models/gemini-3.8-pro-preview", "Gemini 3.8 Pro", ["generateContent"]),
                    _sdk_model("models/gemini-3.5-flash-lite", "Gemini 3.5 Flash-Lite", ["generateContent"]),
                    _sdk_model("models/gemini-3.8-flash", "Gemini 3.8 Flash", ["generateContent"]),
                ]
            )

    monkeypatch.setattr(genai, "Client", FakeClient)
    listed = list_gemini_models(api_key=secret_key)
    assert listed.ok is True
    assert captured["api_key"] == secret_key

    ranked = rank_free_tier_models(listed.models)
    ids = [m.model_id for m in ranked]
    assert "text-embedding-004" not in ids
    assert "gemini-2.0-flash" not in ids
    assert "gemini-3.8-pro-preview" not in ids
    assert ids == ["gemini-3.8-flash", "gemini-3.5-flash-lite"]


def test_sdk_response_parsing_max_tokens_and_503_backoff(monkeypatch) -> None:
    secret_key = "AIzaSySyntheticTestKeyValueDoNotLeak123"
    monkeypatch.setattr(gemini_client.time, "sleep", lambda _s: None)
    calls: list[dict] = []

    class FakeClient503AndMaxTokens:
        def __init__(self, *, api_key: str, http_options=None):
            self.models = SimpleNamespace(generate_content=self._gen)

        def _gen(self, *, model: str, contents=None, config=None):
            max_tok = getattr(config, "max_output_tokens", None)
            calls.append({"model": model, "max_output_tokens": max_tok})
            n = len(calls)
            if n <= 2:
                # 1 & 2: Simulate HTTP 503 UNAVAILABLE -> must retry with backoff on SAME model
                raise genai_errors.APIError(
                    503,
                    {"error": {"code": 503, "message": "Overloaded", "status": "UNAVAILABLE"}},
                )
            if n == 3:
                # 3: Empty parts with finishReason MAX_TOKENS (no KeyError!) -> must bump to 1024
                return _sdk_response(
                    text=None,
                    parts=[SimpleNamespace(thought=True, text="thinking...")],
                    finish_reason="MAX_TOKENS",
                )
            # 4: Clean success via candidate parts fallback even if response.text is None
            return _sdk_response(
                text=None,
                parts=[SimpleNamespace(thought=False, text="OK")],
                finish_reason="STOP",
            )

    monkeypatch.setattr(genai, "Client", FakeClient503AndMaxTokens)
    res = verify_gemini_connection(api_key=secret_key, model="gemini-3.8-flash")
    assert res.ok is True
    assert res.status_code == 200
    assert res.text == "OK"
    assert res.finish_reason == "STOP"
    assert res.model_used == "gemini-3.8-flash"
    assert len(calls) == 4
    assert calls[0]["max_output_tokens"] == MIN_VERIFICATION_MAX_TOKENS
    assert calls[3]["max_output_tokens"] == 1024
    assert all(c["model"] == "gemini-3.8-flash" for c in calls)


def test_sdk_error_classification_never_exposes_key(monkeypatch) -> None:
    secret_key = "AIzaSySyntheticTestKeyValueDoNotLeak123"
    monkeypatch.setattr(gemini_client.time, "sleep", lambda _s: None)

    def _mock_client(fn):
        class C:
            def __init__(self, *, api_key: str, http_options=None):
                self.models = SimpleNamespace(generate_content=fn)

        return C

    # Invalid API key
    monkeypatch.setattr(
        genai,
        "Client",
        _mock_client(
            lambda **kw: (_ for _ in ()).throw(
                genai_errors.APIError(
                    400,
                    {"error": {"code": 400, "message": f"API key not valid {secret_key}", "status": "INVALID_ARGUMENT"}},
                )
            )
        ),
    )
    inv = verify_gemini_connection(api_key=secret_key, model="gemini-3.8-flash")
    assert inv.ok is False
    assert inv.error_code == "invalid_key"
    assert secret_key not in inv.message

    # Quota exceeded (429)
    monkeypatch.setattr(
        genai,
        "Client",
        _mock_client(
            lambda **kw: (_ for _ in ()).throw(
                genai_errors.APIError(
                    429,
                    {"error": {"code": 429, "message": "Quota exceeded", "status": "RESOURCE_EXHAUSTED"}},
                )
            )
        ),
    )
    quota = verify_gemini_connection(api_key=secret_key, model="gemini-3.8-flash")
    assert quota.ok is False
    assert quota.error_code == "quota_exceeded"
    assert secret_key not in quota.message

    # Empty non-truncated response reports sanitized finish_reason cleanly
    gemini_client.clear_gemini_runtime_state()
    monkeypatch.setattr(
        genai,
        "Client",
        _mock_client(lambda **kw: _sdk_response(text=None, parts=[], finish_reason="SAFETY", block_reason="SAFETY")),
    )
    empty = call_gemini_generate_content(
        api_key=secret_key,
        model="gemini-3.8-flash",
        payload={"contents": [{"parts": [{"text": "Hi"}]}]},
    )
    assert empty.ok is False
    assert empty.error_code == "empty_response"
    assert empty.diagnostic is not None
    assert empty.diagnostic["finish_reason"] == "SAFETY"
    assert empty.diagnostic["block_reason"] == "SAFETY"

    # AUTO sentinel resolves via ListModels without hardcoding obsolete IDs
    class AutoClient:
        def __init__(self, *, api_key: str, http_options=None):
            self.models = SimpleNamespace(
                list=lambda: [_sdk_model("models/gemini-3.8-flash", "Gemini 3.8 Flash", ["generateContent"])],
                generate_content=lambda **kw: _sdk_response(text="OK", finish_reason="STOP"),
            )

    gemini_client._DISCOVERED_AUTO_MODEL = None
    monkeypatch.setattr(genai, "Client", AutoClient)
    auto_res = verify_gemini_connection(api_key=secret_key, model=AUTO_MODEL_SENTINEL)
    assert auto_res.ok is True
    assert auto_res.model_used == "gemini-3.8-flash"


def test_setup_gemini_upsert_preserves_postgres_and_existing_env(tmp_path: Path) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text(
        "# PostgreSQL\n"
        "DATABASE_URL=postgresql+psycopg://postgres@127.0.0.1:5432/Dinospeak_db\n"
        "AUTH_SECRET_KEY=preserve-this-secret\n"
        "GEMINI_API_KEY=old-key\n",
        encoding="utf-8",
    )

    _upsert_env_preserve_all(
        env_file,
        updates={
            "GEMINI_API_KEY": "new-free-tier-key-value",
            "GEMINI_MODEL": "gemini-3.8-flash",
        },
    )

    content = env_file.read_text(encoding="utf-8")
    assert "# PostgreSQL" in content
    assert "DATABASE_URL=postgresql+psycopg://postgres@127.0.0.1:5432/Dinospeak_db" in content
    assert "AUTH_SECRET_KEY=preserve-this-secret" in content
    assert "GEMINI_API_KEY=new-free-tier-key-value" in content
    assert "GEMINI_MODEL=gemini-3.8-flash" in content
    assert "old-key" not in content


def test_api_responses_never_expose_gemini_key(monkeypatch) -> None:
    fake_secret = "AIzaSyNeverLeakThisInApiResponses98765"
    monkeypatch.setenv("GEMINI_API_KEY", fake_secret)
    monkeypatch.setenv("GEMINI_MODEL", "gemini-3.8-flash")
    get_settings.cache_clear()

    try:
        client = TestClient(app)
        settings = get_settings()
        tok = client.post(
            "/api/v1/admin/login",
            json={"username": settings.ADMIN_USERNAME, "password": settings.ADMIN_PASSWORD},
        ).json()["access_token"]
        hdr = {"Authorization": f"Bearer {tok}"}

        res_health = client.get("/api/v1/health")
        assert fake_secret not in res_health.text

        for admin_path in ("/api/v1/admin/dashboard", "/api/v1/admin/settings"):
            res = client.get(admin_path, headers=hdr)
            assert res.status_code == 200
            assert res.json()["gemini_configured"] is True
            assert res.json()["gemini_model"] == "gemini-3.8-flash"
            assert fake_secret not in res.text
    finally:
        get_settings.cache_clear()
