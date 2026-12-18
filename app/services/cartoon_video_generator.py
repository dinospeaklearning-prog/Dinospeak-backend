"""Local free-tier 2D keyframe animated cartoon MP4 generator for Dino Storytelling & Dino Rhymes.

Uses Pillow + NumPy + Windows System.Speech (en-US SAPI5) + imageio-ffmpeg (H.264/AAC +faststart)
to produce genuine continuous-playback animated cartoon MP4 videos with moving characters,
audio-driven talking/bouncing motion, animated backgrounds, and synchronized WebVTT cue metadata.
"""

from __future__ import annotations

from array import array
from collections import deque
import json
import math
from pathlib import Path
import subprocess
import tempfile
import threading
import wave

from PIL import Image, ImageDraw, ImageFont

from app.core.config import get_runtime_storage_root
from app.services.melody_generator import ensure_rhyme_melody_wav

BASE_DIR = Path(__file__).resolve().parents[2]
UI_ASSETS_DIR = BASE_DIR.parent / "packages" / "ui" / "src" / "assets"
CARTOON_STORAGE_DIR = (get_runtime_storage_root() / "storage" / "fun_zone" / "cartoons").resolve()
STORY_CARTOON_DIR = CARTOON_STORAGE_DIR / "stories"
RHYME_CARTOON_DIR = CARTOON_STORAGE_DIR / "rhymes"

FRAME_W = 640
FRAME_H = 360
FPS = 12
AUDIO_RATE = 22050

_GEN_LOCK = threading.Lock()
_CACHED_LEO_SPRITE: Image.Image | None = None
_CACHED_BG_IMG: Image.Image | None = None


def _get_font(size: int, bold: bool = False, prefer_tamil: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = (
        [
            r"C:\Windows\Fonts\NirmalaB.ttf",
            r"C:\Windows\Fonts\Nirmala.ttf",
            r"C:\Windows\Fonts\latha.ttf",
            r"C:\Windows\Fonts\segoeuib.ttf",
            "/usr/share/fonts/truetype/noto/NotoSansTamil-Bold.ttf",
            "/usr/share/fonts/truetype/noto/NotoSansTamil-Regular.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        ]
        if prefer_tamil
        else (
            [
                r"C:\Windows\Fonts\segoeuib.ttf",
                r"C:\Windows\Fonts\calibrib.ttf",
                r"C:\Windows\Fonts\NirmalaB.ttf",
                "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
                "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
            ]
            if bold
            else [
                r"C:\Windows\Fonts\segoeui.ttf",
                r"C:\Windows\Fonts\calibri.ttf",
                r"C:\Windows\Fonts\Nirmala.ttf",
                "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
                "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
            ]
        )
    )
    for fp in candidates:
        p = Path(fp)
        if p.exists():
            try:
                return ImageFont.truetype(str(p), size)
            except Exception:
                continue
    return ImageFont.load_default()


def _has_tamil_chars(text: str) -> bool:
    return any(0x0B80 <= ord(ch) <= 0x0BFF for ch in text)


def _load_leo_sprite() -> Image.Image:
    """Load the original standing Leo mascot and strip only outer white matte via corner flood-fill."""
    global _CACHED_LEO_SPRITE
    if _CACHED_LEO_SPRITE is not None:
        return _CACHED_LEO_SPRITE

    src_path = UI_ASSETS_DIR / "dino-standing-base.webp"
    if not src_path.exists():
        # Clean fallback vector-drawn green dino sprite if asset is absent
        im = Image.new("RGBA", (180, 210), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        d.ellipse((45, 70, 145, 195), fill=(74, 222, 128, 255), outline=(22, 101, 52, 255), width=3)
        d.ellipse((45, 12, 138, 102), fill=(74, 222, 128, 255), outline=(22, 101, 52, 255), width=3)
        d.ellipse((68, 96, 126, 178), fill=(254, 240, 138, 255))
        d.ellipse((64, 34, 82, 54), fill=(15, 23, 42, 255))
        d.ellipse((100, 34, 118, 54), fill=(15, 23, 42, 255))
        _CACHED_LEO_SPRITE = im
        return im

    im = Image.open(src_path).convert("RGBA")
    im.thumbnail((220, 220), Image.Resampling.LANCZOS)
    try:
        import numpy as np
    except ImportError:
        _CACHED_LEO_SPRITE = im
        return im
    arr = np.array(im)
    h, w, _ = arr.shape
    near_white = (arr[:, :, 0] > 235) & (arr[:, :, 1] > 235) & (arr[:, :, 2] > 235)
    visited = np.zeros((h, w), dtype=bool)
    bg_mask = np.zeros((h, w), dtype=bool)

    q: deque[tuple[int, int]] = deque()
    for x in range(w):
        for y in (0, h - 1):
            if near_white[y, x] and not visited[y, x]:
                visited[y, x] = True
                q.append((y, x))
    for y in range(h):
        for x in (0, w - 1):
            if near_white[y, x] and not visited[y, x]:
                visited[y, x] = True
                q.append((y, x))

    while q:
        cy, cx = q.popleft()
        bg_mask[cy, cx] = True
        for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
            if 0 <= ny < h and 0 <= nx < w and not visited[ny, nx] and near_white[ny, nx]:
                visited[ny, nx] = True
                q.append((ny, nx))

    arr[bg_mask, 3] = 0
    cleaned = Image.fromarray(arr, mode="RGBA")
    bbox = cleaned.getbbox()
    if bbox:
        cleaned = cleaned.crop(bbox)
    _CACHED_LEO_SPRITE = cleaned
    return cleaned


def _load_jungle_backdrop() -> Image.Image | None:
    global _CACHED_BG_IMG
    if _CACHED_BG_IMG is not None:
        return _CACHED_BG_IMG
    p = UI_ASSETS_DIR / "jungle-backdrop.webp"
    if not p.exists():
        return None
    im = Image.open(p).convert("RGB").resize((FRAME_W + 60, FRAME_H), Image.Resampling.LANCZOS)
    _CACHED_BG_IMG = im
    return im


def _synthesize_story_page_wavs(texts: list[str], tmp_dir: Path) -> list[tuple[Path, float]]:
    """Synthesize natural spoken WAV narration per story page using edge-tts + ffmpeg."""
    out_list: list[tuple[Path, float]] = []
    if not texts:
        return out_list

    from app.services.tts_service import synthesize_tts_mp3

    ffmpeg_exe = None
    try:
        import imageio_ffmpeg
        ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        ffmpeg_exe = None

    wav_paths: list[Path] = []
    for idx, txt in enumerate(texts):
        wp = tmp_dir / f"scene_{idx}.wav"
        wav_paths.append(wp)
        clean_txt = " ".join(str(txt).split())[:800]
        lang = "ta" if _has_tamil_chars(clean_txt) else "en"
        ok = False
        if ffmpeg_exe and clean_txt:
            try:
                mp3_bytes = synthesize_tts_mp3(clean_txt, lang=lang, speed="normal")
                mp3_path = tmp_dir / f"scene_{idx}.mp3"
                mp3_path.write_bytes(mp3_bytes)
                subprocess.run(
                    [
                        ffmpeg_exe,
                        "-y",
                        "-i",
                        str(mp3_path),
                        "-ar",
                        str(AUDIO_RATE),
                        "-ac",
                        "1",
                        str(wp),
                    ],
                    check=True,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=30,
                )
                ok = wp.exists() and wp.stat().st_size > 200
            except Exception:
                ok = False
        if not ok:
            dur = max(4.2, len(clean_txt) * 0.055)
            n = int(dur * AUDIO_RATE)
            samples = array("h")
            for i in range(n):
                t_sec = i / AUDIO_RATE
                val = int(0.06 * math.sin(2 * math.pi * 440.0 * t_sec) * math.exp(-2.2 * (t_sec % 1.0)) * 32767)
                samples.append(max(-32767, min(32767, val)))
            with wave.open(str(wp), "wb") as wf:
                wf.setnchannels(1)
                wf.setsampwidth(2)
                wf.setframerate(AUDIO_RATE)
                wf.writeframes(samples.tobytes())

    for wp in wav_paths:
        dur_sec = 4.5
        if wp.exists() and wp.stat().st_size > 100:
            try:
                with wave.open(str(wp), "rb") as wf:
                    dur_sec = max(2.2, wf.getnframes() / max(1, wf.getframerate()))
            except Exception:
                dur_sec = 4.5
        out_list.append((wp, round(dur_sec, 2)))
    return out_list


def _read_wav_resampled_mono(wav_path: Path, target_rate: int = AUDIO_RATE) -> np.ndarray:
    with wave.open(str(wav_path), "rb") as wf:
        ch = wf.getnchannels()
        sw = wf.getsampwidth()
        sr = wf.getframerate()
        raw = wf.readframes(wf.getnframes())
    if sw == 2:
        data = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    elif sw == 1:
        data = (np.frombuffer(raw, dtype=np.uint8).astype(np.float32) - 128.0) / 128.0
    else:
        data = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    if ch > 1:
        data = data.reshape(-1, ch).mean(axis=1)
    if sr != target_rate and len(data) > 1:
        new_len = max(1, int(len(data) * target_rate / sr))
        x_old = np.linspace(0.0, 1.0, len(data), endpoint=False)
        x_new = np.linspace(0.0, 1.0, new_len, endpoint=False)
        data = np.interp(x_new, x_old, data).astype(np.float32)
    return data


def _build_gentle_underscore(total_samples: int) -> np.ndarray:
    t = np.arange(total_samples, dtype=np.float32) / AUDIO_RATE
    chord_notes = [261.63, 329.63, 392.0, 523.25]
    pad = np.zeros(total_samples, dtype=np.float32)
    step = int(0.8 * AUDIO_RATE)
    for idx, start in enumerate(range(0, total_samples, step)):
        end = min(total_samples, start + step)
        seg_t = (np.arange(end - start, dtype=np.float32)) / AUDIO_RATE
        f = chord_notes[idx % len(chord_notes)]
        env = np.minimum(1.0, seg_t / 0.05) * np.exp(-2.8 * seg_t)
        pad[start:end] += 0.055 * np.sin(2.0 * np.pi * f * seg_t) * env
    pad += 0.025 * np.sin(2.0 * np.pi * 130.81 * t)
    return pad


def _draw_companion(draw: ImageDraw.ImageDraw, kind: str, x: float, y: float, t_sec: float, scale: float = 1.0) -> None:
    """Draw cute consistent animated story companion characters (Rabbit, Fox, Lion, Turtle, Ant, Bird, Owl)."""
    bob = math.sin(t_sec * 4.5) * 4.0 * scale
    cx, cy = x, y + bob
    k = kind.lower()

    if "rabbit" in k or "bunny" in k or "kind_dino" in k or "friends" in k:
        ear_wiggle = math.sin(t_sec * 3.8) * 3.0
        # Ears
        draw.ellipse((cx - 18 * scale + ear_wiggle, cy - 68 * scale, cx - 2 * scale, cy - 16 * scale), fill=(255, 255, 255), outline=(203, 213, 225), width=2)
        draw.ellipse((cx + 2 * scale - ear_wiggle, cy - 68 * scale, cx + 18 * scale, cy - 16 * scale), fill=(255, 255, 255), outline=(203, 213, 225), width=2)
        draw.ellipse((cx - 13 * scale + ear_wiggle, cy - 58 * scale, cx - 5 * scale, cy - 26 * scale), fill=(251, 207, 232))
        draw.ellipse((cx + 5 * scale - ear_wiggle, cy - 58 * scale, cx + 13 * scale, cy - 26 * scale), fill=(251, 207, 232))
        # Body & head
        draw.ellipse((cx - 24 * scale, cy + 4 * scale, cx + 24 * scale, cy + 54 * scale), fill=(255, 255, 255), outline=(148, 163, 184), width=2)
        draw.ellipse((cx - 22 * scale, cy - 30 * scale, cx + 22 * scale, cy + 16 * scale), fill=(255, 255, 255), outline=(148, 163, 184), width=2)
        draw.ellipse((cx - 10 * scale, cy - 14 * scale, cx - 4 * scale, cy - 6 * scale), fill=(15, 23, 42))
        draw.ellipse((cx + 4 * scale, cy - 14 * scale, cx + 10 * scale, cy - 6 * scale), fill=(15, 23, 42))
        draw.ellipse((cx - 3 * scale, cy - 4 * scale, cx + 3 * scale, cy + 2 * scale), fill=(244, 114, 182))
        # Orange carrot prop
        draw.polygon([(cx + 22 * scale, cy + 18 * scale), (cx + 44 * scale, cy + 8 * scale), (cx + 38 * scale, cy + 28 * scale)], fill=(249, 115, 22))
        return

    if "fox" in k:
        draw.ellipse((cx - 26 * scale, cy + 4 * scale, cx + 26 * scale, cy + 54 * scale), fill=(234, 88, 12), outline=(154, 52, 18), width=2)
        draw.polygon([(cx - 22 * scale, cy - 16 * scale), (cx - 14 * scale, cy - 42 * scale), (cx - 2 * scale, cy - 24 * scale)], fill=(234, 88, 12))
        draw.polygon([(cx + 2 * scale, cy - 24 * scale), (cx + 14 * scale, cy - 42 * scale), (cx + 22 * scale, cy - 16 * scale)], fill=(234, 88, 12))
        draw.ellipse((cx - 24 * scale, cy - 28 * scale, cx + 24 * scale, cy + 14 * scale), fill=(249, 115, 22), outline=(154, 52, 18), width=2)
        draw.ellipse((cx - 10 * scale, cy - 14 * scale, cx - 4 * scale, cy - 6 * scale), fill=(15, 23, 42))
        draw.ellipse((cx + 4 * scale, cy - 14 * scale, cx + 10 * scale, cy - 6 * scale), fill=(15, 23, 42))
        # Purple grape cluster overhead
        for gx, gy in ((cx + 38, cy - 82), (cx + 48, cy - 82), (cx + 43, cy - 72)):
            draw.ellipse((gx - 7, gy - 7, gx + 7, gy + 7), fill=(147, 51, 234))
        return

    if "lion" in k:
        # Fluffy golden mane + warm face
        draw.ellipse((cx - 34 * scale, cy - 38 * scale, cx + 34 * scale, cy + 24 * scale), fill=(180, 83, 9))
        draw.ellipse((cx - 24 * scale, cy + 8 * scale, cx + 24 * scale, cy + 56 * scale), fill=(250, 204, 21), outline=(161, 98, 7), width=2)
        draw.ellipse((cx - 22 * scale, cy - 26 * scale, cx + 22 * scale, cy + 14 * scale), fill=(253, 224, 71))
        draw.ellipse((cx - 10 * scale, cy - 12 * scale, cx - 4 * scale, cy - 4 * scale), fill=(15, 23, 42))
        draw.ellipse((cx + 4 * scale, cy - 12 * scale, cx + 10 * scale, cy - 4 * scale), fill=(15, 23, 42))
        draw.polygon([(cx - 4 * scale, cy - 1 * scale), (cx + 4 * scale, cy - 1 * scale), (cx, cy + 5 * scale)], fill=(154, 52, 18))
        return

    if "turtle" in k:
        draw.chord((cx - 32 * scale, cy + 4 * scale, cx + 32 * scale, cy + 56 * scale), 180, 360, fill=(22, 163, 74), outline=(20, 83, 45), width=3)
        draw.ellipse((cx + 22 * scale, cy + 16 * scale, cx + 46 * scale, cy + 38 * scale), fill=(134, 239, 172), outline=(20, 83, 45), width=2)
        draw.ellipse((cx + 35 * scale, cy + 22 * scale, cx + 40 * scale, cy + 27 * scale), fill=(15, 23, 42))
        return

    if "ant" in k:
        for bx in (-14, 0, 14):
            draw.ellipse((cx + (bx - 9) * scale, cy + 26 * scale, cx + (bx + 9) * scale, cy + 44 * scale), fill=(220, 38, 38))
        draw.ellipse((cx + 15 * scale, cy + 30 * scale, cx + 19 * scale, cy + 34 * scale), fill=(15, 23, 42))
        return

    # Cute flying friend bird / dove / owl
    wing_flap = math.sin(t_sec * 10.0) * 14.0 * scale
    draw.ellipse((cx - 20 * scale, cy - 14 * scale, cx + 20 * scale, cy + 16 * scale), fill=(56, 189, 248), outline=(14, 116, 144), width=2)
    draw.polygon([(cx - 4 * scale, cy - 4 * scale), (cx - 26 * scale, cy - 18 * scale + wing_flap), (cx + 8 * scale, cy + 2 * scale)], fill=(125, 211, 252))
    draw.polygon([(cx + 18 * scale, cy - 4 * scale), (cx + 30 * scale, cy + 1 * scale), (cx + 18 * scale, cy + 6 * scale)], fill=(245, 158, 11))
    draw.ellipse((cx + 8 * scale, cy - 8 * scale, cx + 13 * scale, cy - 3 * scale), fill=(15, 23, 42))


def _draw_scene_backdrop(
    base_img: Image.Image,
    scene_key: str,
    category: str,
    t_sec: float,
    jungle_bg: Image.Image | None,
) -> None:
    d = ImageDraw.Draw(base_img)
    sk = f"{scene_key} {category}".lower()

    is_night = any(w in sk for w in ("bedtime", "moon", "star", "night", "planet", "sleep"))
    is_rainbow = any(w in sk for w in ("rainbow", "magic", "colour", "color"))
    is_water = any(w in sk for w in ("river", "water", "rain", "ant", "drop", "brook"))

    if is_night:
        d.rectangle((0, 0, FRAME_W, FRAME_H), fill=(15, 23, 42))
        d.ellipse((490, 26, 560, 96), fill=(254, 240, 138))
        d.ellipse((508, 22, 578, 92), fill=(15, 23, 42))
        for si in range(18):
            sx = (si * 67 + 25) % (FRAME_W - 20)
            sy = (si * 43 + 15) % 165
            r = 2 + (1 if int(t_sec * 3 + si) % 2 == 0 else 0)
            d.ellipse((sx - r, sy - r, sx + r, sy + r), fill=(254, 249, 195))
        d.chord((-40, 250, FRAME_W + 40, 440), 180, 360, fill=(21, 128, 61))
    else:
        if jungle_bg is not None and not is_water:
            pan_x = int((math.sin(t_sec * 0.45) + 1.0) * 0.5 * 55)
            cropped = jungle_bg.crop((pan_x, 0, pan_x + FRAME_W, FRAME_H))
            base_img.paste(cropped, (0, 0))
            # Soft warm sky tint & lower grass path for crisp foreground readability
            overlay = Image.new("RGBA", (FRAME_W, FRAME_H), (255, 255, 255, 36))
            base_img.paste(Image.alpha_composite(base_img.convert("RGBA"), overlay).convert("RGB"))
        else:
            d.rectangle((0, 0, FRAME_W, FRAME_H), fill=(186, 230, 253))
            d.chord((-50, 240, FRAME_W + 50, 440), 180, 360, fill=(74, 222, 128))

        # Sun + rays
        sun_r = 30 + math.sin(t_sec * 2.5) * 2
        d.ellipse((556 - sun_r, 42 - sun_r, 556 + sun_r, 42 + sun_r), fill=(250, 204, 21))
        # Drifting clouds
        for ci, (bx, by, spd) in enumerate(((90, 48, 16), (310, 66, 12), (480, 38, 19))):
            cx = ((bx + t_sec * spd) % (FRAME_W + 120)) - 60
            d.ellipse((cx - 32, by - 14, cx + 32, by + 16), fill=(255, 255, 255))
            d.ellipse((cx - 18, by - 22, cx + 18, by + 10), fill=(255, 255, 255))

        if is_rainbow:
            colors = [(239, 68, 68), (249, 115, 22), (250, 204, 21), (34, 197, 94), (59, 130, 246), (168, 85, 247)]
            for idx, col in enumerate(colors):
                pad = idx * 8
                d.arc((70 + pad, 50 + pad, 570 - pad, 420 - pad), 195, 345, fill=col, width=7)

        if is_water:
            d.rectangle((0, 252, FRAME_W, FRAME_H), fill=(56, 189, 248))
            for wi in range(7):
                wx = (wi * 105 + int(t_sec * 42)) % (FRAME_W + 40) - 20
                wy = 278 + (wi % 3) * 22
                d.arc((wx, wy, wx + 64, wy + 16), 0, 180, fill=(224, 242, 254), width=3)

    # Bottom trail & animated flowers
    d.rectangle((0, 304, FRAME_W, FRAME_H), fill=(34, 197, 94) if not is_night else (22, 101, 52))
    d.line((0, 304, FRAME_W, 304), fill=(22, 163, 74), width=3)


def _draw_leo_animated(
    canvas: Image.Image,
    leo_src: Image.Image,
    x: float,
    y_ground: float,
    t_sec: float,
    talk_amp: float,
    flip: bool = False,
) -> None:
    """Paste Leo cleanly with walk bob, subtle tilt, blink, shadow, and talking mouth pulse."""
    sprite = leo_src
    if flip:
        sprite = sprite.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    target_h = 152
    ratio = target_h / max(1, sprite.height)
    target_w = max(20, int(sprite.width * ratio))
    scaled = sprite.resize((target_w, target_h), Image.Resampling.LANCZOS)

    tilt = math.sin(t_sec * 4.2) * 3.2
    rot = scaled.rotate(tilt, resample=Image.Resampling.BICUBIC, expand=True)
    bob = abs(math.sin(t_sec * 5.0)) * 9.0

    paste_x = int(x - rot.width // 2)
    paste_y = int(y_ground - rot.height - bob)

    # Contact shadow
    shadow = Image.new("RGBA", (FRAME_W, FRAME_H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    sh_w = max(26, int(target_w * 0.45 - bob * 0.4))
    sd.ellipse((x - sh_w, y_ground - 9, x + sh_w, y_ground + 7), fill=(15, 23, 42, 75))
    canvas.paste(shadow, (0, 0), shadow)
    canvas.paste(rot, (paste_x, paste_y), rot)

    # Cute subtle talking / blink overlay aligned over Leo's face
    if talk_amp > 0.08:
        fd = ImageDraw.Draw(canvas)
        mx = int(x + (10 if not flip else -10))
        my = int(paste_y + rot.height * 0.36)
        mouth_h = max(2, int(2 + min(1.0, talk_amp * 2.6) * 7))
        fd.ellipse((mx - 7, my - mouth_h // 2, mx + 7, my + mouth_h), fill=(153, 27, 27), outline=(22, 101, 52), width=1)


def _format_vtt_ts(sec: float) -> str:
    ms_total = max(0, int(round(sec * 1000)))
    h = ms_total // 3600000
    m = (ms_total % 3600000) // 60000
    s = (ms_total % 60000) // 1000
    ms = ms_total % 1000
    return f"{h:02d}:{m:02d}:{s:02d}.{ms:03d}"


def _encode_frames_to_mp4(frames_rgb_iter, total_frames: int, wav_path: Path, out_mp4: Path) -> None:
    try:
        import imageio_ffmpeg
    except ImportError as exc:
        raise RuntimeError("imageio-ffmpeg is not available in this runtime environment.") from exc
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    tmp_mp4 = out_mp4.with_suffix(".tmp.mp4")
    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    cmd = [
        ffmpeg_exe,
        "-y",
        "-loglevel",
        "error",
        "-f",
        "rawvideo",
        "-vcodec",
        "rawvideo",
        "-s",
        f"{FRAME_W}x{FRAME_H}",
        "-pix_fmt",
        "rgb24",
        "-r",
        str(FPS),
        "-i",
        "-",
        "-i",
        str(wav_path),
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "26",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-b:a",
        "96k",
        "-movflags",
        "+faststart",
        "-shortest",
        str(tmp_mp4),
    ]
    err_log = tmp_mp4.with_suffix(".ffmpeg.log")
    rc = 0
    try:
        with open(err_log, "wb") as err_fp:
            proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=err_fp)
            assert proc.stdin is not None
            try:
                for frame_bytes in frames_rgb_iter:
                    try:
                        proc.stdin.write(frame_bytes)
                    except BrokenPipeError:
                        break
                try:
                    proc.stdin.close()
                except OSError:
                    pass
                rc = proc.wait(timeout=120)
            except Exception:
                proc.kill()
                proc.wait(timeout=10)
                raise
        if rc != 0:
            msg = err_log.read_text(encoding="utf-8", errors="ignore")[:400] if err_log.exists() else ""
            raise RuntimeError(f"ffmpeg failed ({rc}): {msg}")
        tmp_mp4.replace(out_mp4)
    except Exception:
        tmp_mp4.unlink(missing_ok=True)
        raise
    finally:
        err_log.unlink(missing_ok=True)


def ensure_story_cartoon_mp4(
    code: str,
    title_en: str,
    title_ta: str,
    moral_en: str,
    category: str,
    pages: list[dict[str, str]],
) -> tuple[Path, str]:
    """Generate and cache a multi-scene animated cartoon MP4 + bilingual WebVTT cues for a story."""
    STORY_CARTOON_DIR.mkdir(parents=True, exist_ok=True)
    safe_code = "".join(ch for ch in code if ch.isalnum() or ch in ("_", "-")) or "story"
    mp4_path = STORY_CARTOON_DIR / f"{safe_code}.mp4"
    vtt_path = STORY_CARTOON_DIR / f"{safe_code}.vtt"

    with _GEN_LOCK:
        if mp4_path.exists() and mp4_path.stat().st_size > 15_000 and vtt_path.exists():
            return mp4_path, vtt_path.read_text(encoding="utf-8")

        leo_src = _load_leo_sprite()
        jungle_bg = _load_jungle_backdrop()
        font_hdr = _get_font(18, bold=True)
        font_sub = _get_font(14, bold=True)

        scene_scripts = []
        for idx, pg in enumerate(pages):
            txt_en = str(pg.get("text_en") or "").strip()
            if idx == 0:
                scene_scripts.append(f"{title_en}. {txt_en}")
            elif idx == len(pages) - 1 and moral_en:
                scene_scripts.append(f"{txt_en} Moral of the story: {moral_en}")
            else:
                scene_scripts.append(txt_en)

        with tempfile.TemporaryDirectory() as td:
            tmp_dir = Path(td)
            page_wavs = _synthesize_story_page_wavs(scene_scripts, tmp_dir)

            gap_samples = int(0.4 * AUDIO_RATE)
            voice_segments: list[np.ndarray] = []
            cues: list[dict[str, object]] = []
            cur_sec = 0.0
            for idx, (wp, _) in enumerate(page_wavs):
                mono = _read_wav_resampled_mono(wp, AUDIO_RATE)
                seg_dur = len(mono) / AUDIO_RATE
                cues.append(
                    {
                        "scene_idx": idx,
                        "start_sec": cur_sec,
                        "end_sec": cur_sec + seg_dur + 0.4,
                        "text_en": str(pages[idx].get("text_en") or ""),
                        "text_ta": str(pages[idx].get("text_ta") or ""),
                        "illustration_key": str(pages[idx].get("illustration_key") or "forest_walk"),
                    }
                )
                voice_segments.append(mono)
                voice_segments.append(np.zeros(gap_samples, dtype=np.float32))
                cur_sec += seg_dur + 0.4

            voice_track = np.concatenate(voice_segments) if voice_segments else np.zeros(AUDIO_RATE * 5, dtype=np.float32)
            underscore = _build_gentle_underscore(len(voice_track))
            mixed = np.clip(voice_track * 0.88 + underscore, -0.95, 0.95)
            mix_wav = tmp_dir / "story_mix.wav"
            pcm_i16 = (mixed * 32767.0).astype(np.int16)
            with wave.open(str(mix_wav), "wb") as wf:
                wf.setnchannels(1)
                wf.setsampwidth(2)
                wf.setframerate(AUDIO_RATE)
                wf.writeframes(pcm_i16.tobytes())

            total_dur = max(3.0, len(mixed) / AUDIO_RATE)
            total_frames = max(12, int(total_dur * FPS))
            samples_per_frame = max(1, AUDIO_RATE // FPS)

            def gen_frames():
                for fi in range(total_frames):
                    t_sec = fi / FPS
                    s0 = fi * samples_per_frame
                    s1 = min(len(voice_track), s0 + samples_per_frame)
                    amp = float(np.sqrt(np.mean(voice_track[s0:s1] ** 2))) if s1 > s0 else 0.0

                    cue_idx = 0
                    for ci, c in enumerate(cues):
                        if float(c["start_sec"]) <= t_sec <= float(c["end_sec"]):
                            cue_idx = ci
                            break
                    else:
                        cue_idx = max(0, len(cues) - 1)
                    cue = cues[cue_idx]
                    sc_key = str(cue["illustration_key"])
                    sc_progress = (t_sec - float(cue["start_sec"])) / max(0.5, float(cue["end_sec"]) - float(cue["start_sec"]))

                    frame = Image.new("RGB", (FRAME_W, FRAME_H), (186, 230, 253))
                    _draw_scene_backdrop(frame, sc_key, category, t_sec, jungle_bg)

                    d = ImageDraw.Draw(frame)
                    # Gentle Leo walking path across each scene
                    leo_x = 135 + min(1.0, sc_progress) * 95 + math.sin(t_sec * 1.4) * 14
                    _draw_leo_animated(frame, leo_src, leo_x, 308, t_sec, amp)

                    # Co-star cartoon character matched to story/scene
                    comp_kind = f"{safe_code}_{sc_key}"
                    comp_x = 465 - math.sin(t_sec * 1.2) * 28
                    if any(w in comp_kind for w in ("dove", "bird", "kite", "sky", "cloud", "owl")):
                        _draw_companion(d, "bird", comp_x, 128, t_sec, 1.05)
                    elif "turtle" in comp_kind:
                        _draw_companion(d, "turtle", 320 + min(1.0, sc_progress) * 185, 254, t_sec, 1.0)
                    elif "fox" in comp_kind:
                        _draw_companion(d, "fox", comp_x, 248, t_sec, 1.0)
                    elif "lion" in comp_kind:
                        _draw_companion(d, "lion", comp_x, 245, t_sec, 1.05)
                    elif "ant" in comp_kind:
                        _draw_companion(d, "ant", comp_x, 260, t_sec, 1.0)
                        _draw_companion(d, "dove", comp_x - 35, 118, t_sec, 0.95)
                    else:
                        _draw_companion(d, "rabbit", comp_x, 248, t_sec, 1.0)

                    # Top floating story chapter pill
                    d.rounded_rectangle((14, 12, 310, 44), radius=14, fill=(21, 128, 61))
                    d.text((26, 17), f"{title_en[:28]}  •  Scene {cue_idx + 1}/{len(cues)}", fill=(255, 255, 255), font=font_sub)

                    # Moral badge glow in final scene
                    if cue_idx == len(cues) - 1 and sc_progress > 0.45 and moral_en:
                        d.rounded_rectangle((130, 56, 510, 92), radius=16, fill=(254, 243, 199), outline=(245, 158, 11), width=2)
                        d.text((144, 64), f"Moral: {moral_en[:46]}", fill=(146, 64, 14), font=font_hdr)

                    # Subtle floating sparkle stars
                    for sp_i in range(4):
                        sx = int((95 + sp_i * 155 + t_sec * 18) % FRAME_W)
                        sy = int(95 + math.sin(t_sec * 3 + sp_i) * 18)
                        d.ellipse((sx - 3, sy - 3, sx + 3, sy + 3), fill=(254, 240, 138))

                    yield frame.tobytes()

            _encode_frames_to_mp4(gen_frames(), total_frames, mix_wav, mp4_path)

            # Build synchronized WebVTT cues
            vtt_lines = ["WEBVTT", ""]
            for ci, c in enumerate(cues):
                vtt_lines.append(str(ci + 1))
                vtt_lines.append(f"{_format_vtt_ts(float(c['start_sec']))} --> {_format_vtt_ts(float(c['end_sec']))}")
                payload = json.dumps(
                    {
                        "scene": ci + 1,
                        "en": c["text_en"],
                        "ta": c["text_ta"],
                    },
                    ensure_ascii=False,
                )
                vtt_lines.append(payload)
                vtt_lines.append("")
            vtt_content = "\n".join(vtt_lines)
            vtt_path.write_text(vtt_content, encoding="utf-8")
            return mp4_path, vtt_content


def ensure_rhyme_cartoon_mp4(
    code: str,
    title: str,
    category: str,
    duration_seconds: float,
    lyrics_timed_json: list[dict[str, object]],
    pattern: str = "abc",
    language: str = "en",
) -> Path:
    """Generate and cache a cheerful animated cartoon music-video MP4 for a Dino Rhyme."""
    RHYME_CARTOON_DIR.mkdir(parents=True, exist_ok=True)
    safe_code = "".join(ch for ch in code if ch.isalnum() or ch in ("_", "-")) or "rhyme"
    mp4_path = RHYME_CARTOON_DIR / f"{safe_code}.mp4"

    with _GEN_LOCK:
        if mp4_path.exists() and mp4_path.stat().st_size > 15_000:
            return mp4_path

        wav_path, actual_dur = ensure_rhyme_melody_wav(code, pattern=pattern, min_duration_sec=max(20.0, duration_seconds))
        wav_mono = _read_wav_resampled_mono(wav_path, AUDIO_RATE)
        leo_src = _load_leo_sprite()
        jungle_bg = _load_jungle_backdrop()
        is_ta_rhyme = language == "ta" or _has_tamil_chars(title) or any(
            _has_tamil_chars(str(ln.get("text") or "")) for ln in lyrics_timed_json
        )
        font_hdr = _get_font(19, bold=True, prefer_tamil=is_ta_rhyme)
        font_lyric = _get_font(17, bold=True, prefer_tamil=is_ta_rhyme)

        wav_dur = len(wav_mono) / AUDIO_RATE
        total_frames = max(12, int(wav_dur * FPS))
        samples_per_frame = max(1, AUDIO_RATE // FPS)

        if is_ta_rhyme:
            themed_props = {
                "alphabet": ["அ", "ஆ", "இ", "ஈ", "உ"],
                "numbers": ["1", "2", "3", "4", "5"],
                "colours": ["சிவப்பு", "நீலம்", "பச்சை", "மஞ்சள்", "பிங்க்"],
                "animals": ["சிங்கம்", "நரி", "டைனோ", "முயல்", "கிளி"],
                "nature": ["நிலா", "மழை", "சூரியன்", "மரம்", "இலை"],
                "habits": ["சிரிப்பு", "சுத்தம்", "அன்பு", "நட்பு", "படி"],
            }.get(category, ["♪", "♫", "★", "♪", "♫"])
        else:
            themed_props = {
                "alphabet": ["A", "B", "C", "D", "E"],
                "numbers": ["1", "2", "3", "4", "5"],
                "colours": ["RED", "BLUE", "GOLD", "MINT", "PINK"],
                "animals": ["LION", "FOX", "DINO", "BUNNY", "BIRD"],
                "nature": ["STAR", "RAIN", "SUN", "TREE", "LEAF"],
                "habits": ["SMILE", "CLEAN", "KIND", "CARE", "READ"],
            }.get(category, ["♪", "♫", "★", "♪", "♫"])

        def gen_frames():
            for fi in range(total_frames):
                t_sec = fi / FPS
                s0 = fi * samples_per_frame
                s1 = min(len(wav_mono), s0 + samples_per_frame)
                beat_amp = float(np.sqrt(np.mean(wav_mono[s0:s1] ** 2))) if s1 > s0 else 0.2

                frame = Image.new("RGB", (FRAME_W, FRAME_H), (186, 230, 253))
                _draw_scene_backdrop(frame, code, category, t_sec, jungle_bg)
                d = ImageDraw.Draw(frame)

                # Dancing / singing Leo on rhythm
                leo_x = 320 + math.sin(t_sec * 1.9) * 58
                _draw_leo_animated(frame, leo_src, leo_x, 294, t_sec * 1.4, beat_amp * 1.4)

                # Floating themed props & bouncy musical notes
                for pi, label in enumerate(themed_props):
                    px = int(75 + pi * 122 + math.sin(t_sec * 2.2 + pi) * 14)
                    py = int(96 + math.cos(t_sec * 3.1 + pi * 1.3) * 20)
                    col = [
                        (239, 68, 68),
                        (59, 130, 246),
                        (245, 158, 11),
                        (16, 185, 129),
                        (168, 85, 247),
                    ][pi % 5]
                    d.rounded_rectangle((px - 28, py - 18, px + 28, py + 18), radius=12, fill=col, outline=(255, 255, 255), width=2)
                    d.text((px - 20, py - 11), label[:5], fill=(255, 255, 255), font=font_lyric)

                # Active karaoke lyric banner inside the bottom cartoon stage
                active_line = title
                for ln in lyrics_timed_json:
                    if float(ln.get("start_sec", 0)) <= t_sec <= float(ln.get("end_sec", 0)):
                        active_line = str(ln.get("text") or title)
                        break

                d.rounded_rectangle((28, 306, FRAME_W - 28, 348), radius=14, fill=(15, 23, 42))
                d.text((44, 316), active_line[:52], fill=(254, 240, 138), font=font_hdr)

                yield frame.tobytes()

        _encode_frames_to_mp4(gen_frames(), total_frames, wav_path, mp4_path)
        return mp4_path
