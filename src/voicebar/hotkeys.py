from __future__ import annotations

import time
from typing import Callable

from pynput import keyboard

# Right Option is also an ordinary modifier: Option+arrow moves by word,
# Option+E types an accent. A real key pressed this soon after Right Option
# went down means it's being used as a modifier, not to dictate, so the
# recording is cancelled instead of transcribing key clicks into the text.
SHORTCUT_WINDOW_SECONDS = 1.0

_MODIFIERS = frozenset(
    getattr(keyboard.Key, name)
    for name in (
        "alt", "alt_l", "alt_r", "alt_gr", "shift", "shift_l", "shift_r",
        "ctrl", "ctrl_l", "ctrl_r", "cmd", "cmd_l", "cmd_r", "caps_lock",
    )
    if hasattr(keyboard.Key, name)
)


def cancel_reason(key, held_seconds: float, injected: bool) -> str | None:
    """Why a key pressed while Right Option is held should cancel the
    recording: "esc", "shortcut", or None to keep recording."""
    if injected or key in _MODIFIERS:
        return None  # our own live typing, or another modifier going down
    if key == keyboard.Key.esc:
        return "esc"
    if held_seconds <= SHORTCUT_WINDOW_SECONDS:
        return "shortcut"
    return None

# macOS virtual keycode for Right Option (kVK_RightOption).
RIGHT_OPTION_KEYCODE = 61


# Device-dependent modifier bit for Right Option (NX_DEVICERALTKEYMASK) and
# the device-independent "some Option key" bit (kCGEventFlagMaskAlternate).
_RIGHT_ALT_DEVICE_MASK = 0x40
_ALT_MASK = 0x80000

# Ways to read whether Right Option is physically held, most specific first.
# No single one is reliable everywhere: the HID key state read "up" on every
# press on David's Mac (2026-12-03 log: `key state unreadable` each time),
# and a key delivered by remapping software or a programmable keyboard only
# shows up in the session state. The watchdog watches every source that
# agreed the key was down at press time (see down_sources) and stops a
# recording only when all of them read "up".
#
# Our own synthesized typing can flip a source to "up" while the key is still
# held: the events live typing posts carry no Option modifier, which
# overwrites the modifier-flag state (observed 2026-12-04: every dictation
# was cut off within a second of the first typed words). The watchdog
# therefore re-checks its sources after each typing burst and drops the ones
# that changed (app.py:_ptt_watchdog).
KEY_SOURCES = ("hid-key", "session-key", "hid-flag", "session-flag", "session-alt")


def _read_source(source: str) -> bool | None:
    try:
        import Quartz

        hid = Quartz.kCGEventSourceStateHIDSystemState
        session = Quartz.kCGEventSourceStateCombinedSessionState
        if source == "hid-key":
            return bool(Quartz.CGEventSourceKeyState(hid, RIGHT_OPTION_KEYCODE))
        if source == "session-key":
            return bool(Quartz.CGEventSourceKeyState(session, RIGHT_OPTION_KEYCODE))
        if source == "hid-flag":
            return bool(Quartz.CGEventSourceFlagsState(hid) & _RIGHT_ALT_DEVICE_MASK)
        if source == "session-flag":
            return bool(Quartz.CGEventSourceFlagsState(session) & _RIGHT_ALT_DEVICE_MASK)
        if source == "session-alt":
            return bool(Quartz.CGEventSourceFlagsState(session) & _ALT_MASK)
    except Exception:  # noqa: BLE001
        return None
    return None


def right_option_reads() -> dict[str, bool | None]:
    """Every source's current reading (True = down, None = unreadable)."""
    return {source: _read_source(source) for source in KEY_SOURCES}


def down_sources(
    reads: dict[str, bool | None], exclude: frozenset[str] | set[str] = frozenset()
) -> list[str]:
    """Sources that read "down", most specific first — call while the key is
    known to be held. Empty if no source can see the key (watchdog can't arm)."""
    return [s for s in KEY_SOURCES if reads.get(s) is True and s not in exclude]


def right_option_down(source: str = "hid-key") -> bool | None:
    """State of Right Option according to `source`, independent of the event
    tap. None if it can't be read. A cheap, non-blocking call."""
    return _read_source(source)


def _warm_ax_trust() -> None:
    """Resolve HIServices.AXIsProcessTrusted once, on the calling thread.

    pynput's two listener threads each call AXIsProcessTrusted() on startup.
    pyobjc-core 12.2's lazy-import machinery is not thread-safe when it first
    resolves a symbol: the winner does `funcmap.pop(name)` and a racing thread
    hits `KeyError: 'AXIsProcessTrusted'`, killing that listener (so PTT never
    fires). Touching it once here caches it in the module dict; every later
    access is a plain, thread-safe lookup.
    """
    try:
        import HIServices

        HIServices.AXIsProcessTrusted()
    except Exception as e:  # noqa: BLE001
        print(f"[hotkeys] AX trust warmup skipped: {e}", flush=True)


class HotkeyManager:
    """Two listeners running in background threads:
    1. PTT listener for Right Option (alt_r)
    2. GlobalHotKeys for Ctrl+Alt+S (speak)
    """

    def __init__(
        self,
        on_ptt_down: Callable[[], None],
        on_ptt_up: Callable[[], None],
        on_speak: Callable[[], None],
        on_ptt_cancel: Callable[[str], None] | None = None,
        on_ptt_command: Callable[[], None] | None = None,
    ) -> None:
        self._on_ptt_down = on_ptt_down
        self._on_ptt_up = on_ptt_up
        self._on_speak = on_speak
        self._on_ptt_cancel = on_ptt_cancel
        self._on_ptt_command = on_ptt_command
        self._ptt_active = False
        self._ptt_pressed_at = 0.0
        self._ptt_cancelled = False
        self._ptt_listener: keyboard.Listener | None = None
        self._speak_listener: keyboard.GlobalHotKeys | None = None

    def _is_right_option(self, key) -> bool:
        return key == keyboard.Key.alt_r

    def _on_press(self, key, injected: bool = False) -> None:
        if self._is_right_option(key):
            if not self._ptt_active:
                self._ptt_active = True
                self._ptt_pressed_at = time.monotonic()
                self._ptt_cancelled = False
                try:
                    self._on_ptt_down()
                except Exception as e:  # noqa: BLE001
                    print(f"[hotkeys] on_ptt_down error: {e}", flush=True)
            return
        if not self._ptt_active or self._ptt_cancelled:
            return
        if key == keyboard.Key.shift_r and not injected:
            # Right Shift during the hold: this recording is a Command Mode
            # instruction for the selected text, not dictation.
            if self._on_ptt_command is not None:
                try:
                    self._on_ptt_command()
                except Exception as e:  # noqa: BLE001
                    print(f"[hotkeys] on_ptt_command error: {e}", flush=True)
            return
        if self._on_ptt_cancel is None:
            return
        reason = cancel_reason(key, time.monotonic() - self._ptt_pressed_at, injected)
        if reason is not None:
            self._ptt_cancelled = True  # once per press; key-up then no-ops
            try:
                self._on_ptt_cancel(reason)
            except Exception as e:  # noqa: BLE001
                print(f"[hotkeys] on_ptt_cancel error: {e}", flush=True)

    def _on_release(self, key, injected: bool = False) -> None:
        if self._is_right_option(key) and self._ptt_active:
            self._ptt_active = False
            try:
                self._on_ptt_up()
            except Exception as e:  # noqa: BLE001
                print(f"[hotkeys] on_ptt_up error: {e}", flush=True)

    def reset_ptt(self) -> None:
        """Forget a press whose key-up event never arrived (see
        app.py:_ptt_watchdog), so the next press starts a new recording."""
        self._ptt_active = False

    def start(self) -> None:
        _warm_ax_trust()
        right_option_reads()  # import Quartz now, not lazily on a hot path
        self._ptt_listener = keyboard.Listener(
            on_press=self._on_press, on_release=self._on_release
        )
        self._ptt_listener.start()
        self._speak_listener = keyboard.GlobalHotKeys(
            {"<ctrl>+<alt>+s": self._safe_speak}
        )
        self._speak_listener.start()

    def _safe_speak(self) -> None:
        try:
            self._on_speak()
        except Exception as e:  # noqa: BLE001
            print(f"[hotkeys] on_speak error: {e}", flush=True)

    def stop(self) -> None:
        if self._ptt_listener is not None:
            self._ptt_listener.stop()
        if self._speak_listener is not None:
            self._speak_listener.stop()
