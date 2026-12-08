"""Opt-in saving of dictation clips for model benchmarking.

Off by default. When on, every successful dictation writes the audio and the
text that was typed to `~/Documents/codewithvoice-clips/` as a `.wav`/`.txt`
pair — the format `scripts/bench_asr.py --clips` reads. Correct the `.txt`
by hand to turn it into a reference transcript.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

CLIPS_DIR = Path.home() / "Documents" / "codewithvoice-clips"


def save(wav_bytes: bytes, text: str, directory: Path = CLIPS_DIR) -> Path:
    """Write one clip pair; returns the .wav path."""
    directory.mkdir(parents=True, exist_ok=True)
    stem = datetime.now().strftime("clip_%Y-%m-%d_%H-%M-%S")
    wav = directory / f"{stem}.wav"
    n = 1
    while wav.exists():  # two clips within the same second
        n += 1
        wav = directory / f"{stem}_{n}.wav"
    wav.write_bytes(wav_bytes)
    wav.with_suffix(".txt").write_text(text.strip() + "\n", encoding="utf-8")
    return wav
