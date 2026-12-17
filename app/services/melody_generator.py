"""Pure-Python gentle musical melody WAV synthesizer for Dino Rhymes accompaniment."""

from pathlib import Path
import math
import struct
import wave

from app.core.config import get_runtime_storage_root

SAMPLE_RATE = 22050
MELODY_STORAGE_DIR = (get_runtime_storage_root() / "storage" / "fun_zone" / "melodies").resolve()

NOTE_FREQ: dict[str, float] = {
    "R": 0.0,
    "C4": 261.63,
    "D4": 293.66,
    "E4": 329.63,
    "F4": 349.23,
    "G4": 392.00,
    "A4": 440.00,
    "B4": 493.88,
    "C5": 523.25,
    "D5": 587.33,
    "E5": 659.25,
    "F5": 698.46,
    "G5": 783.99,
    "A5": 880.00,
    "C3": 130.81,
    "F3": 174.61,
    "G3": 196.00,
    "A3": 220.00,
}

# Distinct cheer-filled public-domain / original kids' melodies (note, beats, bass)
_ABC_TWINKLE_SEQ: list[tuple[str, float, str]] = [
    ("C4", 1.0, "C3"), ("C4", 1.0, "C3"), ("G4", 1.0, "C3"), ("G4", 1.0, "C3"),
    ("A4", 1.0, "F3"), ("A4", 1.0, "F3"), ("G4", 2.0, "C3"),
    ("F4", 1.0, "F3"), ("F4", 1.0, "F3"), ("E4", 1.0, "C3"), ("E4", 1.0, "C3"),
    ("D4", 1.0, "G3"), ("D4", 1.0, "G3"), ("C4", 2.0, "C3"),
    ("G4", 1.0, "C3"), ("G4", 1.0, "G3"), ("F4", 1.0, "F3"), ("F4", 1.0, "F3"),
    ("E4", 1.0, "C3"), ("E4", 1.0, "C3"), ("D4", 2.0, "G3"),
    ("G4", 1.0, "C3"), ("G4", 1.0, "G3"), ("F4", 1.0, "F3"), ("F4", 1.0, "F3"),
    ("E4", 1.0, "C3"), ("D4", 1.0, "G3"), ("C4", 2.0, "C3"),
]

_MARCH_SEQ: list[tuple[str, float, str]] = [
    ("C4", 0.75, "C3"), ("E4", 0.75, "C3"), ("G4", 1.0, "C3"), ("E4", 0.75, "G3"),
    ("F4", 0.75, "F3"), ("A4", 1.0, "F3"), ("G4", 1.5, "C3"),
    ("G4", 0.75, "G3"), ("F4", 0.75, "G3"), ("E4", 1.0, "C3"), ("D4", 0.75, "G3"),
    ("E4", 0.75, "C3"), ("G4", 1.0, "G3"), ("C5", 1.5, "C3"),
    ("A4", 0.75, "F3"), ("G4", 0.75, "C3"), ("E4", 1.0, "C3"), ("D4", 0.75, "G3"),
    ("C4", 0.75, "C3"), ("D4", 1.0, "G3"), ("E4", 1.0, "C3"), ("C4", 1.5, "C3"),
]

_BOUNCE_SEQ: list[tuple[str, float, str]] = [
    ("G4", 0.75, "G3"), ("E4", 0.75, "C3"), ("G4", 0.75, "G3"), ("E4", 0.75, "C3"),
    ("F4", 0.75, "F3"), ("D4", 0.75, "G3"), ("C4", 1.5, "C3"),
    ("C4", 0.75, "C3"), ("D4", 0.75, "G3"), ("E4", 0.75, "C3"), ("F4", 0.75, "F3"),
    ("G4", 1.5, "G3"), ("C5", 1.5, "C3"),
    ("A4", 0.75, "F3"), ("G4", 0.75, "C3"), ("F4", 0.75, "F3"), ("E4", 0.75, "C3"),
    ("D4", 0.75, "G3"), ("E4", 0.75, "C3"), ("C4", 1.5, "C3"),
]

_CARNATIC_PENTATONIC_SEQ: list[tuple[str, float, str]] = [
    ("C4", 0.85, "C3"), ("E4", 0.85, "C3"), ("G4", 1.1, "C3"), ("A4", 0.85, "F3"),
    ("C5", 1.3, "C3"), ("A4", 0.85, "F3"), ("G4", 1.1, "C3"),
    ("E4", 0.85, "C3"), ("G4", 0.85, "G3"), ("A4", 0.85, "F3"), ("G4", 1.1, "C3"),
    ("E4", 0.85, "C3"), ("D4", 0.85, "G3"), ("C4", 1.5, "C3"),
    ("G4", 0.85, "C3"), ("A4", 0.85, "F3"), ("C5", 1.2, "C3"), ("D5", 0.85, "G3"),
    ("C5", 0.85, "C3"), ("A4", 0.85, "F3"), ("G4", 1.2, "C3"), ("C4", 1.5, "C3"),
]

MELODY_BANK: dict[str, tuple[list[tuple[str, float, str]], float]] = {
    "abc": (_ABC_TWINKLE_SEQ, 0.56),
    "march": (_MARCH_SEQ, 0.54),
    "bounce": (_BOUNCE_SEQ, 0.52),
    "pentatonic": (_CARNATIC_PENTATONIC_SEQ, 0.58),
}


def ensure_rhyme_melody_wav(code: str, pattern: str = "abc", min_duration_sec: float = 24.0) -> tuple[Path, float]:
    """Generate and cache a cheerful polyphonic instrumental WAV track for the given rhyme."""
    MELODY_STORAGE_DIR.mkdir(parents=True, exist_ok=True)
    safe_code = "".join(ch for ch in code if ch.isalnum() or ch in ("_", "-")) or "rhyme"
    out_path = MELODY_STORAGE_DIR / f"{safe_code}.wav"

    seq, beat_sec = MELODY_BANK.get(pattern, (_ABC_TWINKLE_SEQ, 0.56))
    seq_dur = sum(b * beat_sec for _, b, _ in seq)
    repeats = max(1, math.ceil(min_duration_sec / max(1.0, seq_dur)))
    total_dur = round(seq_dur * repeats, 2)

    if out_path.exists() and out_path.stat().st_size > 16_000:
        return out_path, total_dur

    samples = bytearray()
    for _ in range(repeats):
        for note_name, beats, bass_name in seq:
            freq = NOTE_FREQ.get(note_name, 0.0)
            bass_freq = NOTE_FREQ.get(bass_name, 0.0)
            n_frames = max(1, int(beats * beat_sec * SAMPLE_RATE))
            for i in range(n_frames):
                t = i / SAMPLE_RATE
                rel = i / n_frames
                # Gentle plucked chime + soft flute attack/decay envelope
                attack = min(1.0, t / 0.025)
                release = min(1.0, max(0.0, (1.0 - rel) / 0.14))
                env = attack * release
                decay_plucky = math.exp(-3.6 * t)

                val = 0.0
                if freq > 0:
                    val += (
                        0.46 * math.sin(2.0 * math.pi * freq * t)
                        + 0.16 * math.sin(2.0 * math.pi * (freq * 2.0) * t) * decay_plucky
                    )
                if bass_freq > 0:
                    val += 0.14 * math.sin(2.0 * math.pi * bass_freq * t) * math.exp(-1.5 * t)

                pcm = int(max(-0.92, min(0.92, val * env * 0.65)) * 32767)
                samples.extend(struct.pack("<h", pcm))

    with wave.open(str(out_path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(bytes(samples))

    return out_path, total_dur
