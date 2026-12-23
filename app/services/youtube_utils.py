"""Strict YouTube URL parsing, validation, and safe thumbnail helpers (no external API keys)."""

import json
import re
from typing import Any
import urllib.parse
import urllib.request

from app.schemas.fun_zone import RhymeOut, StorySummaryOut

_YOUTUBE_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")
_YOUTUBE_HOSTS = {
    "youtube.com",
    "www.youtube.com",
    "m.youtube.com",
    "music.youtube.com",
    "youtu.be",
    "www.youtu.be",
    "youtube-nocookie.com",
    "www.youtube-nocookie.com",
}


def extract_youtube_video_id(raw_url: str | None) -> str | None:
    """Extract a canonical 11-character YouTube video ID from watch, share, embed, or shorts URLs."""
    if not raw_url:
        return None
    text = raw_url.strip()
    if _YOUTUBE_ID_RE.match(text):
        return text
    try:
        parsed = urllib.parse.urlparse(text)
    except ValueError:
        return None
    if parsed.scheme not in ("http", "https"):
        return None
    host = (parsed.hostname or "").lower()
    if host not in _YOUTUBE_HOSTS:
        return None

    if "youtu.be" in host:
        seg = parsed.path.strip("/").split("/")[0]
        return seg if _YOUTUBE_ID_RE.match(seg) else None

    if parsed.path == "/watch":
        qs = urllib.parse.parse_qs(parsed.query)
        vid = (qs.get("v") or [""])[0].strip()
        return vid if _YOUTUBE_ID_RE.match(vid) else None

    parts = [p for p in parsed.path.split("/") if p]
    if len(parts) >= 2 and parts[0] in ("embed", "shorts", "live", "v"):
        vid = parts[1].strip()
        return vid if _YOUTUBE_ID_RE.match(vid) else None

    return None


def is_allowed_fun_video_url(raw_url: str | None) -> bool:
    """Accept valid YouTube URLs or internal Fun Zone media paths; reject untrusted external hosts."""
    if raw_url is None or not str(raw_url).strip():
        return True
    s = str(raw_url).strip()
    if s.startswith("/student/fun-zone/media/"):
        return True
    return extract_youtube_video_id(s) is not None


def normalize_fun_video_url(raw_url: str | None) -> str | None:
    if raw_url is None or not str(raw_url).strip():
        return None
    s = str(raw_url).strip()
    if s.startswith("/student/fun-zone/media/"):
        return s
    vid = extract_youtube_video_id(s)
    if vid:
        return f"https://www.youtube.com/watch?v={vid}"
    raise ValueError("Please provide a valid YouTube link (youtube.com/watch?v=..., youtu.be/..., /embed/..., or /shorts/...).")


def youtube_thumbnail_url(video_id: str | None) -> str | None:
    if not video_id:
        return None
    return f"https://i.ytimg.com/vi/{video_id}/hqdefault.jpg"


def probe_youtube_oembed(video_id: str) -> dict | None:
    """Best-effort server-side oEmbed check (free, no API key) for admin URL verification."""
    url = f"https://www.youtube.com/oembed?url=https://www.youtube.com/watch?v={video_id}&format=json"
    req = urllib.request.Request(url, headers={"User-Agent": "DinoSpeak/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=6) as resp:
            if resp.status != 200:
                return None
            data = json.loads(resp.read().decode("utf-8", errors="ignore"))
            return {
                "video_id": video_id,
                "title": data.get("title", ""),
                "author_name": data.get("author_name", ""),
                "thumbnail_url": youtube_thumbnail_url(video_id),
            }
    except Exception:
        return None


def story_to_summary_out(
    st: Any,
    page_count: int = 0,
    pr: Any = None,
    *,
    effective_video_url: str | None = None,
    effective_vtt: str | None = None,
) -> StorySummaryOut:
    """Map FunStory ORM row to StorySummaryOut with canonical YouTube ID and thumbnail."""
    vid_url = effective_video_url if effective_video_url is not None else st.video_url
    yt_id = extract_youtube_video_id(vid_url)
    thumb = st.cover_image_url or youtube_thumbnail_url(yt_id)
    return StorySummaryOut(
        id=st.id,
        code=st.code,
        category=st.category,
        title_en=st.title_en,
        title_ta=st.title_ta,
        description=getattr(st, "description", "") or "",
        cover_key=st.cover_key,
        cover_image_url=st.cover_image_url,
        thumbnail_url=thumb,
        video_url=vid_url,
        youtube_video_id=yt_id,
        has_real_cartoon_video=bool(vid_url),
        duration_seconds=int(getattr(st, "duration_seconds", 0) or 0),
        subtitles_vtt=effective_vtt if effective_vtt is not None else st.subtitles_vtt,
        moral_en=st.moral_en,
        moral_ta=st.moral_ta,
        language_mode=st.language_mode,
        class_min=st.class_min,
        class_max=st.class_max,
        is_published=st.is_published,
        page_count=page_count,
        last_page_number=pr.last_page_number if pr else 1,
        read_completed=bool(pr and pr.read_completed),
        quiz_completed=bool(pr and pr.quiz_completed),
        quiz_score_percent=pr.quiz_score_percent if pr else 0,
    )


def rhyme_to_out(
    rh: Any,
    pr: Any = None,
    *,
    effective_video_url: str | None = None,
) -> RhymeOut:
    """Map FunRhyme ORM row to RhymeOut with canonical YouTube ID and thumbnail."""
    vid_url = effective_video_url if effective_video_url is not None else rh.video_url
    yt_id = extract_youtube_video_id(vid_url)
    thumb = rh.illustration_image_url or youtube_thumbnail_url(yt_id)
    return RhymeOut(
        id=rh.id,
        code=rh.code,
        category=rh.category,
        language=rh.language,
        title=rh.title,
        tamil_title=rh.tamil_title,
        description=getattr(rh, "description", "") or "",
        illustration_key=rh.illustration_key,
        illustration_image_url=rh.illustration_image_url,
        thumbnail_url=thumb,
        audio_url=rh.audio_url,
        video_url=vid_url,
        youtube_video_id=yt_id,
        has_vocal_track=rh.has_vocal_track,
        has_real_cartoon_video=bool(vid_url),
        duration_seconds=rh.duration_seconds,
        lyrics_timed_json=list(rh.lyrics_timed_json or []),
        class_min=rh.class_min,
        class_max=rh.class_max,
        is_published=rh.is_published,
        listened_completed=bool(pr and pr.listened_completed),
        sing_along_completed=bool(pr and pr.sing_along_completed),
        play_count=pr.play_count if pr else 0,
    )
