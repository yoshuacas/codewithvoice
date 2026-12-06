from __future__ import annotations

import json
from pathlib import Path

CONFIG_DIR = Path.home() / ".config" / "codewithvoice"
LEGACY_CONFIG_DIR = Path.home() / ".config" / "gemma-voicebar"
CONFIG_PATH = CONFIG_DIR / "config.json"

DEFAULT_CONFIG = {
    "voice": "af_heart",
    "live_typing": True,
    "mute_summaries": False,
    # Input device name; None follows the macOS default input.
    "input_device": None,
    # The Flow Bar overlay (overlay.py) and whether screen capture can see it.
    "overlay": True,
    "overlay_hidden_from_capture": True,
    # Short system sounds when recording starts and stops.
    "sounds": False,
    # Whisper model repo (engine/asr.py:MODELS) and language code; "auto"
    # detects the language per clip.
    "asr_model": "mlx-community/whisper-small-mlx-q4",
    "language": "en",
    # Text cleanup stages (cleanup.py); they run when Live typing is off.
    "remove_fillers": True,
    "spoken_punctuation": True,
    "format_lists": True,
    # AI edit and Command Mode (ai_edit.py). Both send text to Claude on
    # Amazon Bedrock through the AWS profile below, so both are off until
    # the user turns them on. "styles" maps an app's bundle id to a style
    # name (neutral, formal, casual, code) or "off".
    "ai_edit": False,
    "command_mode": False,
    "ai_aws_profile": None,
    "ai_aws_region": "us-east-1",
    "ai_model": "us.anthropic.claude-haiku-5-5",
    "styles": {},
    # Dictation key (hotkeys.PTT_KEYS), and whether a double-tap of it starts
    # a hands-free recording that the next tap ends.
    "ptt_key": "alt_r",
    "hands_free": True,
    # Lower the system volume while dictating (ducking.py).
    "duck_audio": False,
    # Local history of dictated text (history.py) and how long to keep it.
    "history": True,
    "history_days": 30,
    # Save each dictation's audio + text for benchmarking (clips.py).
    "save_clips": False,
}


def load_config() -> dict:
    path = CONFIG_PATH
    if not path.exists():
        legacy = LEGACY_CONFIG_DIR / "config.json"
        if legacy.exists():
            path = legacy
        else:
            return dict(DEFAULT_CONFIG)
    try:
        return {**DEFAULT_CONFIG, **json.loads(path.read_text())}
    except Exception:
        return dict(DEFAULT_CONFIG)


def save_config(cfg: dict) -> None:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    CONFIG_PATH.write_text(json.dumps(cfg, indent=2))


class Runtime:
    """Mutable in-memory app state."""

    last_injected: str | None = None
