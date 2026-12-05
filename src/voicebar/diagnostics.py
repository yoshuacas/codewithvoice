"""One-click diagnostics report ("Copy diagnostics" in the menu).

Everything needed to diagnose a misbehaving app without a terminal: versions,
permission state, the PTT state machine, audio devices, key-probe readings,
memory, and the log tail. The log carries timings and errors only — never
dictated text — so the report is safe to paste into a bug report.
"""

from __future__ import annotations

import os
import platform
import subprocess
import sys
import time
from importlib import metadata
from pathlib import Path

LOG_PATH = Path.home() / "Library" / "Logs" / "CodeWithVoice.log"
LOG_TAIL_LINES = 150


def _version() -> str:
    try:
        return metadata.version("codewithvoice")
    except Exception:  # noqa: BLE001
        return "unknown"


def _permissions() -> dict[str, object]:
    out: dict[str, object] = {}
    try:
        import HIServices

        out["accessibility"] = bool(HIServices.AXIsProcessTrusted())
    except Exception as e:  # noqa: BLE001
        out["accessibility"] = f"unreadable ({e})"
    try:
        import Quartz

        out["input_monitoring"] = bool(Quartz.CGPreflightListenEventAccess())
    except Exception as e:  # noqa: BLE001
        out["input_monitoring"] = f"unreadable ({e})"
    return out


def _memory() -> str:
    try:
        rss, vsz = subprocess.run(
            ["/bin/ps", "-o", "rss=,vsz=", "-p", str(os.getpid())],
            capture_output=True,
            text=True,
            timeout=5,
            check=True,
        ).stdout.split()
        return f"rss {int(rss) // 1024} MB, vsz {int(vsz) // 1024} MB"
    except Exception as e:  # noqa: BLE001
        return f"unreadable ({e})"


def _audio() -> list[str]:
    from . import recorder

    lines = []
    try:
        import sounddevice as sd

        default = sd.query_devices(kind="input")
        lines.append(
            f"default input: {default['name']} ({int(default['default_samplerate'])} Hz)"
        )
    except Exception as e:  # noqa: BLE001
        lines.append(f"default input: unreadable ({e})")
    lines.append(f"inputs: {', '.join(recorder.list_input_devices()) or 'none'}")
    lines.append(f"device list stale: {recorder.devices_changed()}")
    lines.append(f"stream abandoned (wedged): {recorder._any_wedged}")
    lines.append(f"open streams: {recorder._active_streams}")
    return lines


def log_tail(path: Path = LOG_PATH, lines: int = LOG_TAIL_LINES) -> str:
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return "(no log file — running from a terminal?)"
    return "\n".join(text.splitlines()[-lines:])


def build_report(state: dict[str, object], log_path: Path = LOG_PATH) -> str:
    """Plain-text report. `state` is the app's own view (PTT state, title,
    status line, config, …), rendered as-is under "app"."""
    from .hotkeys import right_option_reads

    sections: list[tuple[str, list[str]]] = [
        (
            "CodeWithVoice diagnostics",
            [
                f"generated: {time.strftime('%Y-%m-%d %H:%M:%S %z')}",
                f"version: {_version()}",
                f"macOS: {platform.mac_ver()[0]} ({platform.machine()})",
                f"python: {sys.version.split()[0]}",
                f"pid: {os.getpid()}",
                f"memory: {_memory()}",
            ],
        ),
        ("app", [f"{k}: {v}" for k, v in state.items()]),
        ("permissions", [f"{k}: {v}" for k, v in _permissions().items()]),
        ("audio", _audio()),
        (
            "right option key (True = down)",
            [f"{k}: {v}" for k, v in right_option_reads().items()],
        ),
        (f"log tail ({log_path})", [log_tail(log_path)]),
    ]
    out: list[str] = []
    for title, lines in sections:
        out.append(f"== {title} ==")
        out.extend(lines)
        out.append("")
    return "\n".join(out)


def copy_to_clipboard(text: str) -> None:
    from AppKit import NSPasteboard, NSPasteboardTypeString

    pb = NSPasteboard.generalPasteboard()
    pb.clearContents()
    pb.setString_forType_(text, NSPasteboardTypeString)
