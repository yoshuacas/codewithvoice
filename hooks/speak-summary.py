#!/usr/bin/env python3
"""Claude Code Stop hook: speak a one-sentence summary of the turn.

Reads the Stop-hook JSON from stdin, takes the reply that ended the turn
(from the payload when Claude Code provides it, otherwise from the transcript
at `transcript_path`), summarizes it with a fast model via `claude -p`, and
drops the result into the codewithvoice speak spool, where the running
CodeWithVoice app picks it up and speaks it through Kokoro. Stdlib-only; degrades to the first sentences of the
response if the summarizer call fails.

Register in settings.json (each Stop entry is a {matcher?, hooks:[...]} group):
    {"hooks": {"Stop": [{"hooks": [{"type": "command",
                         "command": "python3 /abs/path/hooks/speak-summary.py",
                         "async": true, "timeout": 60}]}]}}
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
import time
import uuid
from pathlib import Path

SPOOL_DIR = Path.home() / ".local" / "state" / "codewithvoice" / "speak"
SUMMARY_MODEL = "haiku"
MAX_INPUT_CHARS = 8000  # plenty for a turn; keeps the summary call fast

PROMPT = (
    "Summarize this AI coding assistant's message in ONE short spoken sentence "
    "(under 25 words). Lead with what happened or was found. Include a caveat "
    "only if critical (test failure, blocked, needs user decision). No markdown, "
    "no preamble — output only the sentence.\n\nMessage:\n"
)


# How long to wait for this turn's reply to reach the transcript file, and how
# often to look. Claude Code runs the Stop hook before it has finished
# writing the turn to disk, so the newest entry on disk can still be the
# previous turn's reply (observed 2026-12-07: every summary described the
# reply before the one just given).
TRANSCRIPT_WAIT_SECONDS = 6.0
TRANSCRIPT_POLL_SECONDS = 0.25


def _text_blocks(entry: dict) -> str:
    content = entry.get("message", {}).get("content")
    if not isinstance(content, list):
        return ""
    return "\n".join(
        b.get("text", "") for b in content if isinstance(b, dict) and b.get("type") == "text"
    ).strip()


def _is_user_prompt(entry: dict) -> bool:
    """A message the user typed, as opposed to a tool result or a note the
    harness inserted (both are also logged with type "user")."""
    if entry.get("type") != "user" or entry.get("isMeta") or entry.get("isSidechain"):
        return False
    content = entry.get("message", {}).get("content")
    if isinstance(content, str):
        return bool(content.strip())
    if isinstance(content, list):
        kinds = {b.get("type") for b in content if isinstance(b, dict)}
        return "text" in kinds and "tool_result" not in kinds
    return False


def reply_after_last_prompt(lines: list[str]) -> str:
    """The last assistant text that comes after the user's latest prompt, or
    "" if this turn's reply is not in the transcript yet."""
    reply = ""
    for line in lines:
        try:
            entry = json.loads(line)
        except json.JSONDecodeError:
            continue
        if not isinstance(entry, dict):
            continue
        if _is_user_prompt(entry):
            reply = ""  # a new turn: forget the reply to the earlier prompt
        elif entry.get("type") == "assistant" and not entry.get("isSidechain"):
            text = _text_blocks(entry)
            if text:
                reply = text
    return reply


def final_text(
    payload: dict,
    wait: float = TRANSCRIPT_WAIT_SECONDS,
    poll: float = TRANSCRIPT_POLL_SECONDS,
) -> str:
    """Text of the reply that ended this turn.

    Newer Claude Code versions put it in the payload as
    `last_assistant_message`. Otherwise it has to come from the JSONL
    transcript at `transcript_path`, which may not contain this turn yet:
    wait until a reply appears after the latest prompt and the file has
    stopped growing. If none arrives in time, return "" — saying nothing is
    better than summarizing the previous reply.
    """
    inline = payload.get("last_assistant_message")
    if isinstance(inline, str) and inline.strip():
        return inline.strip()
    path = payload.get("transcript_path")
    if not path:
        return ""
    deadline = time.monotonic() + wait
    previous_size = -1
    while True:
        try:
            raw = Path(path).read_text(encoding="utf-8")
        except OSError:
            return ""
        reply = reply_after_last_prompt(raw.splitlines())
        # Two reads of the same size mean the turn has been written out, so
        # the reply found is the final one and not an earlier note in the turn.
        if reply and len(raw) == previous_size:
            return reply
        previous_size = len(raw)
        if time.monotonic() >= deadline:
            return ""
        time.sleep(poll)


def summarize(text: str) -> str | None:
    try:
        out = subprocess.run(
            ["claude", "-p", "--model", SUMMARY_MODEL],
            input=PROMPT + text[:MAX_INPUT_CHARS],
            capture_output=True,
            text=True,
            timeout=45,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    summary = out.stdout.strip()
    return summary if out.returncode == 0 and summary else None


def first_sentences(text: str, limit: int = 2) -> str:
    text = re.sub(r"```.*?```", " ", text, flags=re.S)
    text = re.sub(r"[*_`#|]", "", text)
    text = re.sub(r"\s+", " ", text).strip()
    parts = re.split(r"(?<=[.!?])\s+", text)
    return " ".join(parts[:limit])


def submit(text: str) -> None:
    SPOOL_DIR.mkdir(parents=True, exist_ok=True)
    tmp = SPOOL_DIR / f".{uuid.uuid4().hex}.tmp"
    tmp.write_text(text, encoding="utf-8")
    tmp.rename(tmp.with_name(tmp.name[1:-4] + ".txt"))


def main() -> None:
    try:
        payload = json.load(sys.stdin)
    except json.JSONDecodeError:
        sys.exit(0)
    text = final_text(payload)
    if not text:
        sys.exit(0)
    speech = summarize(text) or first_sentences(text)
    if speech:
        submit(speech)


if __name__ == "__main__":
    main()
