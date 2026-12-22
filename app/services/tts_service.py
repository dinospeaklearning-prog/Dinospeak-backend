"""Free natural neural speech synthesis with cross-platform cloud + HTTPS fallback.

Tries Microsoft Edge neural TTS (edge-tts) first; if unavailable or blocked on a
serverless host, automatically falls back to free HTTPS Google Translate TTS MP3s
so natural English & Tamil voices work cleanly on both Windows and Vercel Linux.
"""

from __future__ import annotations

import asyncio
import hashlib
import os
from pathlib import Path
import tempfile
import threading
import urllib.parse
import urllib.request

_CACHE_LOCK = threading.Lock()
_CACHE_DIR = Path(tempfile.gettempdir()) / "dinospeak_tts_cache"

VOICE_EN_PRIMARY = "en-IN-NeerjaNeural"
VOICE_EN_FALLBACK = "en-US-AnaNeural"
VOICE_TA_PRIMARY = "ta-IN-PallaviNeural"

_ABBREV_EXPANSIONS: tuple[tuple[str, str], ...] = (
    ("a.m.", "A M"),
    ("p.m.", "P M"),
    ("e.g.", "for example"),
    ("i.e.", "that is"),
)


def _has_tamil_script(text: str) -> bool:
    return any(0x0B80 <= ord(ch) <= 0x0BFF for ch in text)


def _shape_teacher_text(text: str) -> str:
    """Shape punctuation and abbreviations so educational TTS speaks slowly with natural pauses."""
    shaped = " ".join(str(text or "").split()).strip()
    for abbr, spoken in _ABBREV_EXPANSIONS:
        shaped = shaped.replace(abbr, spoken).replace(abbr.upper(), spoken)
    # Encourage clean breathing pauses after sentence boundaries without inserting robotic artifacts
    shaped = shaped.replace("...", ", ").replace(" — ", ", ").replace(" - ", ", ")
    return shaped


def _normalize_rate(speed: str | float | None) -> str:
    if isinstance(speed, (int, float)):
        if speed <= 0.85:
            return "-28%"
        if speed >= 1.12:
            return "+6%"
        return "-10%"
    s = (speed or "normal").strip().lower()
    if s in {"slow", "0.75", "0.8"}:
        return "-28%"
    if s in {"fast", "1.15", "1.2"}:
        return "+6%"
    return "-10%"


def _pick_voices(text: str, lang: str | None) -> list[str]:
    norm_lang = (lang or "auto").strip().lower()
    if norm_lang.startswith("ta") or _has_tamil_script(text):
        return [VOICE_TA_PRIMARY]
    return [VOICE_EN_PRIMARY, VOICE_EN_FALLBACK]


def _chunk_text_for_https_tts(text: str, max_len: int = 180) -> list[str]:
    words = text.split()
    chunks: list[str] = []
    cur = ""
    for w in words:
        cand = f"{cur} {w}".strip() if cur else w
        if len(cand) <= max_len:
            cur = cand
        else:
            if cur:
                chunks.append(cur)
            cur = w[:max_len]
    if cur:
        chunks.append(cur)
    return chunks or [text[:max_len]]


def _fetch_https_tts_mp3(text: str, tl: str, slow: bool) -> bytes:
    out = bytearray()
    tts_speed = "0.35" if slow else "1"
    for chunk in _chunk_text_for_https_tts(text):
        qs = urllib.parse.urlencode(
            {
                "ie": "UTF-8",
                "client": "tw-ob",
                "tl": tl,
                "ttsspeed": tts_speed,
                "q": chunk,
            }
        )
        url = f"https://translate.google.com/translate_tts?{qs}"
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
                "Referer": "https://translate.google.com/",
            },
        )
        with urllib.request.urlopen(req, timeout=8) as resp:
            if resp.status == 200:
                out.extend(resp.read())
    return bytes(out)


async def synthesize_tts_mp3_async(
    text: str,
    *,
    lang: str | None = "en",
    speed: str | float | None = "normal",
) -> bytes:
    """Synthesize natural speech into MP3 bytes using free edge-tts + HTTPS fallback."""
    cleaned = _shape_teacher_text(text)
    if not cleaned:
        raise ValueError("Text is empty.")
    cleaned = cleaned[:1500]
    rate_str = _normalize_rate(speed)
    is_slow = rate_str == "-28%"
    voices = _pick_voices(cleaned, lang)
    resolved_tl = "ta" if ((lang or "").strip().lower().startswith("ta") or _has_tamil_script(cleaned)) else "en"

    _CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cache_key = hashlib.sha256(f"{resolved_tl}|{rate_str}|{cleaned}".encode("utf-8")).hexdigest()
    cache_path = _CACHE_DIR / f"{cache_key}.mp3"
    if cache_path.exists() and cache_path.stat().st_size > 256:
        return cache_path.read_bytes()

    for voice in voices:
        try:
            import edge_tts

            communicate = edge_tts.Communicate(cleaned, voice=voice, rate=rate_str)
            chunks: list[bytes] = []

            async def _collect() -> bytes:
                async for chunk in communicate.stream():
                    if chunk.get("type") == "audio" and chunk.get("data"):
                        chunks.append(chunk["data"])
                return b"".join(chunks)

            audio_bytes = await asyncio.wait_for(_collect(), timeout=6.0)
            if len(audio_bytes) > 256:
                with _CACHE_LOCK:
                    tmp_path = cache_path.with_suffix(f".{os.getpid()}.tmp")
                    tmp_path.write_bytes(audio_bytes)
                    tmp_path.replace(cache_path)
                return audio_bytes
        except Exception:
            continue

    # Reliable cross-platform HTTPS fallback (works cleanly inside Vercel serverless)
    try:
        fallback_bytes = await asyncio.to_thread(_fetch_https_tts_mp3, cleaned, resolved_tl, is_slow)
        if len(fallback_bytes) > 256:
            with _CACHE_LOCK:
                tmp_path = cache_path.with_suffix(f".{os.getpid()}.tmp")
                tmp_path.write_bytes(fallback_bytes)
                tmp_path.replace(cache_path)
            return fallback_bytes
    except Exception:
        pass

    raise RuntimeError("Natural TTS synthesis unavailable.")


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
