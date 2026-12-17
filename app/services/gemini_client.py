"""Official google-genai SDK client with ListModels Free-Tier discovery, sanitized diagnostics, and 503 backoff."""

import base64
from collections import deque
from dataclasses import dataclass
from datetime import datetime, timezone
import json
import logging
import re
import threading
import time
from typing import Any

from google import genai
from google.genai import errors as genai_errors
from google.genai import types as genai_types

logger = logging.getLogger("dinospeak.gemini")

AUTO_MODEL_SENTINEL = "auto"
MAX_503_RETRIES = 2
BACKOFF_BASE_SECONDS = 1.5
MIN_VERIFICATION_MAX_TOKENS = 256
QUOTA_COOLDOWN_SECONDS = 180.0
TRANSIENT_COOLDOWN_SECONDS = 45.0

_VERSION_RE = re.compile(r"gemini-(\d+)(?:\.(\d+))?", re.IGNORECASE)
_CODE_FENCE_RE = re.compile(r"^\s*```(?:json)?\s*|\s*```\s*$", re.IGNORECASE)
_EXCLUDED_FREE_TIER_TOKENS = (
    "embedding",
    "aqa",
    "imagen",
    "veo",
    "lyria",
    "tts",
    "native-audio",
    "robotics",
    "computer-use",
    "deep-research",
    "learnlm",
    "-image",
    "live-",
    "-pro",
    "-ultra",
)
_RETIRED_PREFIXES = (
    "gemini-1.0",
    "gemini-1.5",
    "gemini-2.0",
)

# Stores only non-secret resolved model ID & sanitized Free-Tier health state.
_DISCOVERED_AUTO_MODEL: str | None = None
_CALL_TIMESTAMPS: deque[float] = deque()
_CALL_LOCK = threading.Lock()
DEFAULT_GEMINI_MAX_RPM = 12
_RUNTIME_STATE: dict[str, Any] = {
    "last_error_code": None,
    "last_message": "",
    "cooldown_until": 0.0,
    "last_verified_ok": False,
    "last_verified_at": None,
    "verified_model": None,
}


def clear_gemini_runtime_state() -> None:
    """Reset cached auto-discovered model, RPM window, and cooldown/health state cleanly."""
    global _DISCOVERED_AUTO_MODEL
    _DISCOVERED_AUTO_MODEL = None
    with _CALL_LOCK:
        _CALL_TIMESTAMPS.clear()
    _RUNTIME_STATE.update(
        {
            "last_error_code": None,
            "last_message": "",
            "cooldown_until": 0.0,
            "last_verified_ok": False,
            "last_verified_at": None,
            "verified_model": None,
        }
    )


def _acquire_gemini_budget(max_rpm: int) -> bool:
    """Enforce Free-Tier sliding-window calls-per-minute budget cleanly."""
    limit = max(1, int(max_rpm))
    now = time.monotonic()
    cutoff = now - 60.0
    with _CALL_LOCK:
        while _CALL_TIMESTAMPS and _CALL_TIMESTAMPS[0] <= cutoff:
            _CALL_TIMESTAMPS.popleft()
        if len(_CALL_TIMESTAMPS) >= limit:
            return False
        _CALL_TIMESTAMPS.append(now)
    return True


def parse_gemini_json(raw_text: str) -> Any:
    """Parse Gemini JSON responses reliably, stripping markdown fences if emitted."""
    cleaned = _CODE_FENCE_RE.sub("", (raw_text or "").strip()).strip()
    return json.loads(cleaned)


def _record_runtime_outcome(result: "GeminiCallResult") -> None:
    now_mono = time.monotonic()
    if result.ok:
        _RUNTIME_STATE["last_error_code"] = None
        _RUNTIME_STATE["last_message"] = "Gemini Free Tier responding normally."
        _RUNTIME_STATE["cooldown_until"] = 0.0
        _RUNTIME_STATE["last_verified_ok"] = True
        _RUNTIME_STATE["last_verified_at"] = datetime.now(timezone.utc)
        _RUNTIME_STATE["verified_model"] = result.model_used
        return

    code = result.error_code
    _RUNTIME_STATE["last_error_code"] = code
    _RUNTIME_STATE["last_message"] = result.message
    if code == "invalid_key":
        _RUNTIME_STATE["last_verified_ok"] = False
        _RUNTIME_STATE["cooldown_until"] = 0.0
    elif code == "quota_exceeded":
        _RUNTIME_STATE["cooldown_until"] = now_mono + QUOTA_COOLDOWN_SECONDS
    elif code in ("service_unavailable", "network_error", "billing_required", "model_unavailable"):
        _RUNTIME_STATE["cooldown_until"] = now_mono + TRANSIENT_COOLDOWN_SECONDS


def get_ai_runtime_status(settings: Any) -> dict[str, Any]:
    """Return protected 4-state AI health summary without ever exposing secrets."""
    raw_key = str(getattr(settings, "GEMINI_API_KEY", "") or "").strip()
    configured_model = str(getattr(settings, "GEMINI_MODEL", AUTO_MODEL_SENTINEL) or AUTO_MODEL_SENTINEL).strip()
    resolved_model = _RUNTIME_STATE.get("verified_model") or _DISCOVERED_AUTO_MODEL or configured_model

    last_err = _RUNTIME_STATE.get("last_error_code")
    cooldown_remaining = max(0, int(_RUNTIME_STATE.get("cooldown_until", 0.0) - time.monotonic()))

    if not raw_key or last_err == "invalid_key":
        reason = (
            "Invalid GEMINI_API_KEY rejected by Google AI Studio."
            if last_err == "invalid_key"
            else "GEMINI_API_KEY is missing in backend/.env."
        )
        return {
            "ai_status": "configuration_required",
            "ai_status_label": "Configuration Required",
            "ai_status_detail": f"{reason} Local Python fallback is serving requests safely.",
            "gemini_configured": bool(raw_key) and last_err != "invalid_key",
            "gemini_model": resolved_model,
            "fallback_active": True,
            "free_tier_only": True,
            "cooldown_seconds_remaining": 0,
            "last_verified_at": _RUNTIME_STATE.get("last_verified_at"),
        }

    if cooldown_remaining > 0:
        return {
            "ai_status": "api_temporarily_unavailable",
            "ai_status_label": "API Temporarily Unavailable",
            "ai_status_detail": (
                f"{_RUNTIME_STATE.get('last_message') or 'Gemini Free Tier limit reached.'} "
                f"Local Python fallback is active ({cooldown_remaining}s cooldown)."
            ),
            "gemini_configured": True,
            "gemini_model": resolved_model,
            "fallback_active": True,
            "free_tier_only": True,
            "cooldown_seconds_remaining": cooldown_remaining,
            "last_verified_at": _RUNTIME_STATE.get("last_verified_at"),
        }

    if _RUNTIME_STATE.get("last_verified_ok"):
        return {
            "ai_status": "gemini_connected",
            "ai_status_label": "Gemini Connected",
            "ai_status_detail": (
                f"Google AI Studio Free Tier connected using '{resolved_model}'. "
                "Automatic local Python fallback remains armed on quota/network issues."
            ),
            "gemini_configured": True,
            "gemini_model": resolved_model,
            "fallback_active": False,
            "free_tier_only": True,
            "cooldown_seconds_remaining": 0,
            "last_verified_at": _RUNTIME_STATE.get("last_verified_at"),
        }

    return {
        "ai_status": "local_fallback_active",
        "ai_status_label": "Local Fallback Active",
        "ai_status_detail": (
            "Local Python engine is currently active. GEMINI_API_KEY is present; "
            "click 'Verify Gemini Connection' to run a minimal Free Tier check."
        ),
        "gemini_configured": True,
        "gemini_model": resolved_model,
        "fallback_active": True,
        "free_tier_only": True,
        "cooldown_seconds_remaining": 0,
        "last_verified_at": _RUNTIME_STATE.get("last_verified_at"),
    }


@dataclass(frozen=True)
class GeminiModelInfo:
    """Metadata for a Free-Tier eligible Gemini model returned by ListModels."""

    model_id: str
    display_name: str
    supported_methods: tuple[str, ...]
    input_token_limit: int | None = None
    output_token_limit: int | None = None
    supports_thinking: bool = False
    description: str = ""


@dataclass(frozen=True)
class GeminiModelsListResult:
    """Non-sensitive result from querying client.models.list()."""

    ok: bool
    status_code: int | None
    error_code: str | None
    message: str
    models: tuple[GeminiModelInfo, ...] = ()


@dataclass(frozen=True)
class GeminiCallResult:
    """Structured non-sensitive response from a Gemini API call."""

    ok: bool
    status_code: int | None
    error_code: str | None
    message: str
    text: str | None = None
    model_used: str | None = None
    finish_reason: str | None = None
    diagnostic: dict[str, Any] | None = None


def _sanitize_secret(raw: str, secret: str) -> str:
    if not raw:
        return ""
    if secret and secret in raw:
        return raw.replace(secret, "[REDACTED]")
    return raw


def _classify_api_error(
    exc: genai_errors.APIError,
    *,
    api_key: str,
    model_name: str = "",
) -> tuple[int, str, str]:
    code = int(getattr(exc, "code", 0) or 0)
    status_str = str(getattr(exc, "status", "") or "").upper()
    raw_msg = _sanitize_secret(str(getattr(exc, "message", "") or ""), api_key)
    upper_msg = raw_msg.upper()

    if code in (502, 503, 504) or "UNAVAILABLE" in status_str:
        return (
            code or 503,
            "service_unavailable",
            f"Gemini service temporarily unavailable (HTTP {code or 503} UNAVAILABLE).",
        )

    if "BILLING" in upper_msg or "PAID TIER" in upper_msg or "CREDIT CARD" in upper_msg:
        return (
            code or 403,
            "billing_required",
            f"Model '{model_name}' requires paid billing and was skipped (Free Tier only).",
        )

    if code in (401, 403) or (
        code == 400
        and any(
            marker in upper_msg
            for marker in (
                "API_KEY_INVALID",
                "API KEY NOT VALID",
                "PERMISSION_DENIED",
                "UNAUTHENTICATED",
            )
        )
    ):
        return (
            code or 401,
            "invalid_key",
            "Invalid Gemini API key or access denied. Verify your Google AI Studio Free Tier key.",
        )

    if code == 429 or "RESOURCE_EXHAUSTED" in status_str or "QUOTA" in upper_msg:
        return (
            code or 429,
            "quota_exceeded",
            "Gemini Free Tier quota or rate limit exceeded (HTTP 429). Retry shortly without enabling billing.",
        )

    if code == 404 or "NOT_FOUND" in status_str:
        return (
            code or 404,
            "model_unavailable",
            f"Gemini model '{model_name}' returned HTTP 404 (unavailable for this key).",
        )

    return (
        code or 500,
        "bad_response",
        f"Gemini API error (HTTP {code or 500} {status_str or 'ERROR'}).".strip(),
    )


def _make_client(*, api_key: str, timeout: float) -> genai.Client:
    timeout_ms = max(1000, int(timeout * 1000))
    return genai.Client(
        api_key=api_key,
        http_options=genai_types.HttpOptions(timeout=timeout_ms),
    )


def list_gemini_models(api_key: str, timeout: float = 20.0) -> GeminiModelsListResult:
    """List generateContent-capable models via official google-genai SDK."""
    clean_key = (api_key or "").strip()
    if not clean_key:
        return GeminiModelsListResult(
            ok=False,
            status_code=None,
            error_code="missing_key",
            message="GEMINI_API_KEY is not configured.",
        )

    try:
        client = _make_client(api_key=clean_key, timeout=timeout)
        parsed: list[GeminiModelInfo] = []
        for item in client.models.list():
            raw_name = str(getattr(item, "name", "") or "")
            model_id = raw_name.removeprefix("models/").strip()
            if not model_id:
                continue
            actions = tuple(str(a) for a in (getattr(item, "supported_actions", None) or []))
            if "generateContent" not in actions:
                continue
            parsed.append(
                GeminiModelInfo(
                    model_id=model_id,
                    display_name=str(getattr(item, "display_name", None) or model_id),
                    supported_methods=actions,
                    input_token_limit=getattr(item, "input_token_limit", None),
                    output_token_limit=getattr(item, "output_token_limit", None),
                    supports_thinking=bool(getattr(item, "thinking", False)),
                    description=str(getattr(item, "description", None) or ""),
                )
            )
        return GeminiModelsListResult(
            ok=True,
            status_code=200,
            error_code=None,
            message=f"Discovered {len(parsed)} generateContent models.",
            models=tuple(parsed),
        )
    except genai_errors.APIError as exc:
        code, err_code, msg = _classify_api_error(exc, api_key=clean_key)
        logger.warning("Gemini ListModels failed (%s HTTP %s)", err_code, code)
        return GeminiModelsListResult(
            ok=False,
            status_code=code,
            error_code=err_code,
            message=msg,
        )
    except Exception as exc:
        logger.warning("Gemini ListModels network error (%s)", exc.__class__.__name__)
        return GeminiModelsListResult(
            ok=False,
            status_code=None,
            error_code="network_error",
            message=f"Could not reach Gemini ListModels endpoint ({exc.__class__.__name__}).",
        )


def is_free_tier_eligible_model(model: GeminiModelInfo) -> bool:
    """Confirm model belongs to Free-Tier multimodal Flash family with adequate context."""
    mid = model.model_id.lower()
    if not mid.startswith("gemini-"):
        return False
    if any(mid.startswith(prefix) for prefix in _RETIRED_PREFIXES):
        return False
    if any(tok in mid for tok in _EXCLUDED_FREE_TIER_TOKENS):
        return False
    if "flash" not in mid:
        return False
    if model.input_token_limit is not None and model.input_token_limit < 32_000:
        return False
    if model.output_token_limit is not None and model.output_token_limit < 2048:
        return False
    return True


def _score_free_tier_candidate(model: GeminiModelInfo) -> tuple[int, int, int, int, str] | None:
    if not is_free_tier_eligible_model(model):
        return None
    mid = model.model_id.lower()
    is_standard_flash = 0 if "lite" in mid else 1
    is_stable = 0 if ("preview" in mid or "exp" in mid) else 1
    is_alias_or_base = 0 if "-00" in mid else 1

    match = _VERSION_RE.search(mid)
    major = int(match.group(1)) if match else 0
    minor = int(match.group(2) or 0) if match else 0
    version_score = major * 100 + minor
    if "flash-latest" in mid:
        version_score = max(version_score, 390)

    return (is_stable, is_standard_flash, version_score, is_alias_or_base, mid)


def rank_free_tier_models(
    models: list[GeminiModelInfo] | tuple[GeminiModelInfo, ...],
) -> list[GeminiModelInfo]:
    """Return Free-Tier eligible Flash models ordered best-first."""
    scored: list[tuple[tuple[int, int, int, int, str], GeminiModelInfo]] = []
    for m in models:
        score = _score_free_tier_candidate(m)
        if score is not None:
            scored.append((score, m))
    scored.sort(key=lambda pair: pair[0], reverse=True)
    return [m for _, m in scored]


def _payload_to_sdk_args(
    payload: dict[str, Any],
    *,
    min_tokens: int | None = None,
) -> tuple[Any, genai_types.GenerateContentConfig | None]:
    raw_contents = payload.get("contents") or []
    sdk_parts: list[Any] = []
    for content_item in raw_contents:
        if isinstance(content_item, str):
            sdk_parts.append(content_item)
            continue
        if isinstance(content_item, dict):
            for part in content_item.get("parts") or []:
                if not isinstance(part, dict):
                    continue
                if "text" in part:
                    sdk_parts.append(genai_types.Part.from_text(text=str(part["text"])))
                elif "inline_data" in part and isinstance(part["inline_data"], dict):
                    inline = part["inline_data"]
                    raw_bytes = base64.b64decode(str(inline.get("data") or ""))
                    mime = str(inline.get("mime_type") or "image/png")
                    sdk_parts.append(genai_types.Part.from_bytes(data=raw_bytes, mime_type=mime))

    gen_cfg = payload.get("generationConfig") or {}
    cfg_kwargs: dict[str, Any] = {}
    if "temperature" in gen_cfg:
        cfg_kwargs["temperature"] = gen_cfg["temperature"]
    if "responseMimeType" in gen_cfg:
        cfg_kwargs["response_mime_type"] = gen_cfg["responseMimeType"]

    requested_tokens = gen_cfg.get("maxOutputTokens")
    if min_tokens is not None:
        cfg_kwargs["max_output_tokens"] = max(int(requested_tokens or 0), min_tokens)
    elif requested_tokens is not None:
        cfg_kwargs["max_output_tokens"] = int(requested_tokens)

    sdk_contents: Any = sdk_parts if sdk_parts else ""
    sdk_config = genai_types.GenerateContentConfig(**cfg_kwargs) if cfg_kwargs else None
    return sdk_contents, sdk_config


def _extract_finish_reason(candidate: Any) -> str | None:
    fr = getattr(candidate, "finish_reason", None)
    if fr is None:
        return None
    name = getattr(fr, "name", None)
    return str(name) if name else str(fr)


def _extract_sdk_response(
    response: Any,
) -> tuple[str, str | None, dict[str, Any]]:
    """Safely inspect candidates, finish_reason, parts, and response.text without KeyError."""
    candidates = getattr(response, "candidates", None) or []
    finish_reason = _extract_finish_reason(candidates[0]) if candidates else None
    prompt_feedback = getattr(response, "prompt_feedback", None)
    block_reason_obj = getattr(prompt_feedback, "block_reason", None)
    block_reason = (
        getattr(block_reason_obj, "name", str(block_reason_obj))
        if block_reason_obj is not None
        else None
    )

    text_value = ""
    try:
        sdk_text = getattr(response, "text", None)
        if isinstance(sdk_text, str):
            text_value = sdk_text.strip()
    except Exception:
        sdk_text = None

    part_count = 0
    has_thought_parts = False
    collected_parts: list[str] = []
    if candidates:
        content = getattr(candidates[0], "content", None)
        parts = getattr(content, "parts", None) or []
        part_count = len(parts)
        for p in parts:
            is_thought = bool(getattr(p, "thought", False))
            if is_thought:
                has_thought_parts = True
                continue
            p_text = getattr(p, "text", None)
            if isinstance(p_text, str) and p_text.strip():
                collected_parts.append(p_text.strip())

    if not text_value and collected_parts:
        text_value = "\n".join(collected_parts).strip()

    diagnostic = {
        "candidate_count": len(candidates),
        "part_count": part_count,
        "finish_reason": finish_reason,
        "block_reason": block_reason,
        "thought_parts_only": bool(has_thought_parts and not text_value),
        "text_length": len(text_value),
    }
    return text_value, finish_reason, diagnostic


def _resolve_model(api_key: str, requested_model: str | None) -> str | None:
    global _DISCOVERED_AUTO_MODEL
    clean_model = (requested_model or "").strip()
    if clean_model and clean_model.lower() != AUTO_MODEL_SENTINEL:
        return clean_model.removeprefix("models/")
    if _DISCOVERED_AUTO_MODEL:
        return _DISCOVERED_AUTO_MODEL

    listed = list_gemini_models(api_key)
    if not listed.ok or not listed.models:
        return None
    ranked = rank_free_tier_models(listed.models)
    if ranked:
        _DISCOVERED_AUTO_MODEL = ranked[0].model_id
        return _DISCOVERED_AUTO_MODEL
    return None


def _send_generate_content(
    *,
    api_key: str,
    model_id: str,
    payload: dict[str, Any],
    timeout: float,
    min_output_tokens: int | None = None,
) -> GeminiCallResult:
    client = _make_client(api_key=api_key, timeout=timeout)
    sdk_contents, sdk_config = _payload_to_sdk_args(payload, min_tokens=min_output_tokens)

    response = None
    for attempt in range(MAX_503_RETRIES + 1):
        try:
            response = client.models.generate_content(
                model=model_id,
                contents=sdk_contents,
                config=sdk_config,
            )
            break
        except genai_errors.APIError as exc:
            code, err_code, msg = _classify_api_error(
                exc, api_key=api_key, model_name=model_id
            )
            if err_code == "service_unavailable" and attempt < MAX_503_RETRIES:
                delay = BACKOFF_BASE_SECONDS * (2**attempt)
                logger.warning(
                    "Gemini HTTP %s on '%s'; retrying in %.1fs (%d/%d)",
                    code,
                    model_id,
                    delay,
                    attempt + 1,
                    MAX_503_RETRIES,
                )
                time.sleep(delay)
                continue
            logger.warning("Gemini API failure (%s HTTP %s)", err_code, code)
            return GeminiCallResult(
                ok=False,
                status_code=code,
                error_code=err_code,
                message=msg,
                model_used=model_id,
            )
        except Exception as exc:
            logger.warning("Gemini SDK network error (%s)", exc.__class__.__name__)
            return GeminiCallResult(
                ok=False,
                status_code=None,
                error_code="network_error",
                message=f"Could not connect to Gemini API ({exc.__class__.__name__}).",
                model_used=model_id,
            )

    text_value, finish_reason, diagnostic = _extract_sdk_response(response)
    if text_value:
        return GeminiCallResult(
            ok=True,
            status_code=200,
            error_code=None,
            message="Gemini API responded successfully.",
            text=text_value,
            model_used=model_id,
            finish_reason=finish_reason,
            diagnostic=diagnostic,
        )

    # If MAX_TOKENS exhausted candidate parts (common on thinking models), retry once with 1024 tokens
    current_limit = int(getattr(sdk_config, "max_output_tokens", 0) or 0)
    if finish_reason == "MAX_TOKENS" and (min_output_tokens or current_limit) < 1024:
        logger.warning(
            "Gemini '%s' hit MAX_TOKENS with empty text (%s); retrying with 1024 output tokens",
            model_id,
            diagnostic,
        )
        return _send_generate_content(
            api_key=api_key,
            model_id=model_id,
            payload=payload,
            timeout=timeout,
            min_output_tokens=1024,
        )

    logger.warning(
        "Gemini '%s' returned empty text: finish_reason=%s block_reason=%s candidates=%s",
        model_id,
        diagnostic.get("finish_reason"),
        diagnostic.get("block_reason"),
        diagnostic.get("candidate_count"),
    )
    return GeminiCallResult(
        ok=False,
        status_code=200,
        error_code="empty_response",
        message=(
            "Gemini returned HTTP 200 without text "
            f"(finish_reason={diagnostic.get('finish_reason') or 'NONE'}, "
            f"block_reason={diagnostic.get('block_reason') or 'NONE'}, "
            f"candidates={diagnostic.get('candidate_count', 0)})."
        ),
        model_used=model_id,
        finish_reason=finish_reason,
        diagnostic=diagnostic,
    )


def call_gemini_generate_content(
    *,
    api_key: str,
    model: str | None = AUTO_MODEL_SENTINEL,
    payload: dict[str, Any],
    timeout: float = 30.0,
    respect_cooldown: bool = True,
    max_rpm: int = DEFAULT_GEMINI_MAX_RPM,
) -> GeminiCallResult:
    """Invoke Gemini via google-genai SDK with sanitized errors, RPM guard, quota cooldown, 503 backoff, and 404 recovery."""
    global _DISCOVERED_AUTO_MODEL
    clean_key = (api_key or "").strip()
    if not clean_key:
        res = GeminiCallResult(
            ok=False,
            status_code=None,
            error_code="missing_key",
            message="GEMINI_API_KEY is not configured.",
        )
        _record_runtime_outcome(res)
        return res

    if respect_cooldown and time.monotonic() < _RUNTIME_STATE.get("cooldown_until", 0.0):
        remaining = max(1, int(_RUNTIME_STATE["cooldown_until"] - time.monotonic()))
        return GeminiCallResult(
            ok=False,
            status_code=429 if _RUNTIME_STATE.get("last_error_code") == "quota_exceeded" else 503,
            error_code=_RUNTIME_STATE.get("last_error_code") or "quota_exceeded",
            message=f"Free-Tier cooldown active ({remaining}s remaining); using local Python fallback.",
            model_used=_RUNTIME_STATE.get("verified_model") or _DISCOVERED_AUTO_MODEL,
        )

    if respect_cooldown and not _acquire_gemini_budget(max_rpm):
        res = GeminiCallResult(
            ok=False,
            status_code=429,
            error_code="quota_exceeded",
            message=f"Gemini Free-Tier rate guard reached ({max_rpm} RPM); using local Python fallback.",
            model_used=_RUNTIME_STATE.get("verified_model") or _DISCOVERED_AUTO_MODEL,
        )
        _record_runtime_outcome(res)
        return res

    target_model = _resolve_model(clean_key, model)
    if not target_model:
        res = GeminiCallResult(
            ok=False,
            status_code=None,
            error_code="model_unavailable",
            message="No Free-Tier eligible Gemini Flash generateContent models found for this key.",
        )
        _record_runtime_outcome(res)
        return res

    result = _send_generate_content(
        api_key=clean_key,
        model_id=target_model,
        payload=payload,
        timeout=timeout,
    )
    if result.error_code in ("model_unavailable", "billing_required"):
        listed = list_gemini_models(clean_key)
        if listed.ok and listed.models:
            for candidate in rank_free_tier_models(listed.models):
                if candidate.model_id == target_model:
                    continue
                retry = _send_generate_content(
                    api_key=clean_key,
                    model_id=candidate.model_id,
                    payload=payload,
                    timeout=timeout,
                )
                if retry.ok:
                    _DISCOVERED_AUTO_MODEL = candidate.model_id
                    _record_runtime_outcome(retry)
                    return retry
                if retry.error_code not in ("model_unavailable", "billing_required"):
                    _record_runtime_outcome(retry)
                    return retry
    _record_runtime_outcome(result)
    return result


def verify_gemini_connection(
    api_key: str,
    model: str = AUTO_MODEL_SENTINEL,
) -> GeminiCallResult:
    """Run one minimal Free-Tier request with sufficient output tokens for thinking+reply."""
    return call_gemini_generate_content(
        api_key=api_key,
        model=model,
        payload={
            "contents": [{"parts": [{"text": "Reply cleanly with OK."}]}],
            "generationConfig": {
                "maxOutputTokens": MIN_VERIFICATION_MAX_TOKENS,
                "temperature": 0.0,
            },
        },
        timeout=25.0,
        respect_cooldown=False,
    )
