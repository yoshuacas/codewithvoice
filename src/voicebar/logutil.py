from __future__ import annotations

import sys
import threading
import time


class StampedStream:
    """Text stream wrapper that prefixes every line with a local timestamp.

    The app's diagnosis story is the log file, and "what happened at 10:09?"
    is unanswerable when lines carry no time. Only Python-level writes pass
    through here; native libraries writing straight to fd 2 (PortAudio's
    `||PaMacCore` lines) stay unstamped.
    """

    def __init__(self, stream) -> None:
        self._stream = stream
        self._at_line_start = True
        self._lock = threading.Lock()

    def write(self, text: str) -> int:
        if not text:
            return 0
        with self._lock:
            out: list[str] = []
            for chunk in text.splitlines(keepends=True):
                if self._at_line_start:
                    out.append(time.strftime("%Y-%m-%d %H:%M:%S "))
                out.append(chunk)
                self._at_line_start = chunk.endswith("\n")
            self._stream.write("".join(out))
        return len(text)

    def flush(self) -> None:
        self._stream.flush()

    def __getattr__(self, name: str):
        return getattr(self._stream, name)


def install_timestamps() -> None:
    """Stamp stdout and stderr. Idempotent."""
    for name in ("stdout", "stderr"):
        stream = getattr(sys, name)
        if stream is not None and not isinstance(stream, StampedStream):
            setattr(sys, name, StampedStream(stream))
