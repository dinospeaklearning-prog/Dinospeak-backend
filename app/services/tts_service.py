"""Free natural neural speech synthesis via Microsoft Edge Read Aloud (edge-tts).

Works cross-platform (Windows local + Vercel Linux serverless) without OS speech engines or paid keys.
Caches MP3 files in the system temp directory for instant repeated playback.
"""

from __future__ import annotations

import asyncio
import hashlib
import os
from pathlib import Path
import tempfile
import threading
from typing import Literal

_CACHE_LOCK = threading.Lock()
_CACHE_DIR = Path(tempfile.gettempdir()) / "dinospeak_tts_cache"

VOICE_EN_PRIMARY = "en-IN-NeerjaNeural"
VOICE_EN_FALLBACK = "en-US-AnaNeural"
VOICE_TA_PRIMARY = "ta-IN-PallaviNeural"


def _has_tamil_script(text: str) -> bool:
    return any(0x0B80 <= ord(ch) <= 0x0BFF for ch in text)


def _normalize_rate(speed: str | float | None) -> str:
    if isinstance(speed, (int, float)):
        if speed <= 0.85:
            return "-22%"
        if speed >= 1.12:
            return "+12%"
        return "+0%"
    s = (speed or "normal").strip().lower()
    if s in {"slow", "0.75", "0.8"}:
        return "-24%"
    if s in {"fast", "1.15", "1.2"}:
        return "+12%"
    return "+0%"


def _pick_voices(text: str, lang: str | None) -> list[str]:
    norm_lang = (lang or "auto").strip().lower()
    if norm_lang.startswith("ta") or (norm_lang == "auto" and _has_tamil_script(text)):
        return [VOICE_TA_PRIMARY]
    if _has_tamil_script(text) and norm_lang == "en":
        # Even if UI asks for 'en', Tamil characters must use a Tamil voice to speak legibly
        return [VOICE_TA_PRIMARY]
    return [VOICE_EN_PRIMARY, VOICE_EN_FALLBACK]


async def synthesize_tts_mp3_async(
    text: str,
    *,
    lang: str | None = "en",
    speed: str | float | None = "normal",
) -> bytes:
    """Synthesize natural neural speech into MP3 bytes using free edge-tts."""
    cleaned = " ".join(str(text or "").split()).strip()
    if not cleaned:
        raise ValueError("Text is empty.")
    cleaned = cleaned[:1500]
    rate_str = _normalize_rate(speed)
    voices = _pick_voices(cleaned, lang)

    _CACHE_DIR.mkdir(parents=True, exist_ok=True)
    for voice in voices:
        cache_key = hashlib.sha256(f"{voice}|{rate_str}|{cleaned}".encode("utf-8")).hexdigest()
        cache_path = _CACHE_DIR / f"{cache_key}.mp3"
        if cache_path.exists() and cache_path.stat().st_size > 256:
            return cache_path.read_bytes()

        try:
            import edge_tts

            communicate = edge_tts.Communicate(cleaned, voice=voice, rate=rate_str)
            chunks: list[bytes] = []
            async for chunk in communicate.stream():
                if chunk.get("type") == "audio" and chunk.get("data"):
                    chunks.append(chunk["data"])
            audio_bytes = b"".join(chunks)
            if len(audio_bytes) > 256:
                with _CACHE_LOCK:
                    tmp_path = cache_path.with_suffix(f".{os.getpid()}.tmp")
                    tmp_path.write_bytes(audio_bytes)
                    tmp_path.replace(cache_path)
                return audio_bytes
        except Exception:
            continue

    raise RuntimeError("Neural TTS synthesis unavailable.")


def synthesize_tts_mp3(
    text: str,
    *,
    lang: str | None = "en",
    speed: str | float | None = "normal",
) -> bytes:
    """Thread-safe synchronous wrapper for synthesize_tts_mp3_async."""
    try:
        asyncio.get_running_loop()
        running = True
    except RuntimeError:
        running = False

    if not running:
        return asyncio.run(synthesize_tts_mp3_async(text, lang=lang, speed=speed))

    result: list[bytes] = []
    err: list[BaseException] = []

    def _runner() -> None:
        try:
            result.append(asyncio.run(synthesize_tts_mp3_async(text, lang=lang, speed=speed)))
        except BaseException as exc:  # pragma: no cover
            err.append(exc)

    t = threading.Thread(target=_runner, daemon=True)
    t.start()
    t.join(timeout=20)
    if err:
        raise err[0]
    if not result:
        raise TimeoutError("TTS synthesis timed out.")
    return result[0]
