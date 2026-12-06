"""Lower the system output volume while dictating, then put it back.

Music or a video playing through the speakers gets picked up by the mic and
transcribed. With `duck_audio` on, the volume drops when a recording starts
and returns when it ends. Off by default: it changes a system-wide setting.

Volume is read and set with `osascript`, which takes tens of milliseconds, so
the work happens on one background thread, in order, and never on the
dictation path.
"""

from __future__ import annotations

import queue
import subprocess
import threading
from collections.abc import Callable

DUCK_FACTOR = 0.2  # volume while dictating, as a fraction of the original
MIN_VOLUME_TO_DUCK = 5  # already this quiet (0-100): leave it alone

_READ = [
    "/usr/bin/osascript",
    "-e", "set v to get volume settings",
    "-e", '((output volume of v) as text) & "," & ((output muted of v) as text)',
]


def _run(cmd: list[str]) -> str:
    return subprocess.run(cmd, capture_output=True, text=True, timeout=5, check=True).stdout


def read_volume(run: Callable[[list[str]], str] = _run) -> tuple[int, bool] | None:
    """(volume 0-100, muted), or None when the output has no volume control
    (some HDMI/USB devices report "missing value")."""
    try:
        volume, muted = run(_READ).strip().split(",")
        return int(volume), muted.strip() == "true"
    except (ValueError, subprocess.SubprocessError, OSError):
        return None


def set_volume(volume: int, run: Callable[[list[str]], str] = _run) -> None:
    run(["/usr/bin/osascript", "-e", f"set volume output volume {int(volume)}"])


class Ducker:
    def __init__(self, run: Callable[[list[str]], str] = _run) -> None:
        self._run = run
        # (original volume, volume we set) while ducked.
        self._ducked: tuple[int, int] | None = None
        self._jobs: queue.Queue = queue.Queue()
        self._thread: threading.Thread | None = None

    # ---------- public API (any thread, returns at once) ----------

    def duck(self) -> None:
        self._submit(self._duck)

    def restore(self, wait: float = 0.0) -> None:
        """Put the volume back. `wait` > 0 blocks up to that many seconds for
        it to happen (used at quit)."""
        done = threading.Event()
        self._submit(self._restore, done)
        if wait > 0:
            done.wait(wait)

    # ---------- worker ----------

    def _submit(self, fn, done: threading.Event | None = None) -> None:
        if self._thread is None:
            self._thread = threading.Thread(target=self._loop, daemon=True)
            self._thread.start()
        self._jobs.put((fn, done))

    def _loop(self) -> None:
        while True:
            fn, done = self._jobs.get()
            try:
                fn()
            except Exception as e:  # noqa: BLE001
                print(f"[duck] {fn.__name__.strip('_')} failed: {e}", flush=True)
            finally:
                if done is not None:
                    done.set()

    def _duck(self) -> None:
        if self._ducked is not None:
            return
        state = read_volume(self._run)
        if state is None:
            return
        volume, muted = state
        if muted or volume <= MIN_VOLUME_TO_DUCK:
            return
        set_volume(max(1, round(volume * DUCK_FACTOR)), self._run)
        # The hardware rounds to its own steps; remember what it became.
        after = read_volume(self._run)
        self._ducked = (volume, after[0] if after else volume)

    def _restore(self) -> None:
        if self._ducked is None:
            return
        original, ducked = self._ducked
        self._ducked = None
        state = read_volume(self._run)
        # Only undo our own change: if the user moved the volume while
        # dictating, their setting wins.
        if state is not None and abs(state[0] - ducked) <= 1:
            set_volume(original, self._run)
