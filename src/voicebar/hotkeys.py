from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Callable

from pynput import keyboard

# The dictation key is usually also an ordinary modifier: Option+arrow moves
# by word, Option+E types an accent. A real key pressed this soon after it
# went down means it's being used as a modifier, not to dictate, so the
# recording is cancelled instead of transcribing key clicks into the text.
SHORTCUT_WINDOW_SECONDS = 1.0

# Hands-free: two quick taps of the dictation key start a recording that
# continues with the key up; the next tap ends it. A "tap" is a press shorter
# than TAP_MAX_SECONDS with no other key pressed during it, and the second
# press must start within DOUBLE_TAP_GAP_SECONDS of the first tap's release.
TAP_MAX_SECONDS = 0.35
DOUBLE_TAP_GAP_SECONDS = 0.45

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

@dataclass(frozen=True)
class KeySpec:
    """A key that can be the dictation (push-to-talk) key."""

    name: str  # config value
    label: str  # shown in settings
    key: object  # pynput key
    keycode: int  # macOS virtual keycode
    device_mask: int  # device-dependent modifier bit for this exact key; 0 = not a modifier
    generic_mask: int  # device-independent modifier bit (either side); 0 = not a modifier


# Right-hand modifiers and the function keys external keyboards have. Fn/Globe
# is not offered: it does not reach the event tap as a key.
PTT_KEYS: dict[str, KeySpec] = {
    spec.name: spec
    for spec in (
        KeySpec("alt_r", "Right Option", keyboard.Key.alt_r, 61, 0x40, 0x80000),
        KeySpec("cmd_r", "Right Command", keyboard.Key.cmd_r, 54, 0x10, 0x100000),
        KeySpec("ctrl_r", "Right Control", keyboard.Key.ctrl_r, 62, 0x2000, 0x40000),
        KeySpec("f13", "F13", keyboard.Key.f13, 105, 0, 0),
        KeySpec("f14", "F14", keyboard.Key.f14, 107, 0, 0),
        KeySpec("f15", "F15", keyboard.Key.f15, 113, 0, 0),
    )
}
DEFAULT_PTT_KEY = "alt_r"
_spec = PTT_KEYS[DEFAULT_PTT_KEY]


def ptt_key() -> KeySpec:
    return _spec


def set_ptt_key(name: str) -> None:
    """Choose the dictation key. Unknown names fall back to Right Option."""
    global _spec
    _spec = PTT_KEYS.get(name, PTT_KEYS[DEFAULT_PTT_KEY])


# Ways to read whether the dictation key is physically held, most specific
# first. No single one is reliable everywhere: for Right Option the HID key
# state read "up" on every press on David's Mac (2026-12-03 log: `key state
# unreadable` each time), and a key delivered by remapping software or a
# programmable keyboard only shows up in the session state. The watchdog
# watches every source that agreed the key was down at press time (see
# down_sources) and stops a recording only when all of them read "up".
#
# Our own synthesized typing can flip a source to "up" while the key is still
# held: the events live typing posts carry no modifier, which overwrites the
# modifier-flag state (observed 2026-12-04: every dictation was cut off
# within a second of the first typed words). The watchdog therefore re-checks
# its sources after each typing burst and drops the ones that changed
# (app.py:_ptt_watchdog).
#
# "*-flag" is the modifier bit of this exact key, "session-mod" the bit shared
# by both sides (either Option key). Flag sources read None for keys that are
# not modifiers (F13).
KEY_SOURCES = ("hid-key", "session-key", "hid-flag", "session-flag", "session-mod")


def _read_source(source: str) -> bool | None:
    spec = _spec
    try:
        import Quartz

        hid = Quartz.kCGEventSourceStateHIDSystemState
        session = Quartz.kCGEventSourceStateCombinedSessionState
        if source == "hid-key":
            return bool(Quartz.CGEventSourceKeyState(hid, spec.keycode))
        if source == "session-key":
            return bool(Quartz.CGEventSourceKeyState(session, spec.keycode))
        if source == "hid-flag" and spec.device_mask:
            return bool(Quartz.CGEventSourceFlagsState(hid) & spec.device_mask)
        if source == "session-flag" and spec.device_mask:
            return bool(Quartz.CGEventSourceFlagsState(session) & spec.device_mask)
        if source == "session-mod" and spec.generic_mask:
            return bool(Quartz.CGEventSourceFlagsState(session) & spec.generic_mask)
    except Exception:  # noqa: BLE001
        return None
    return None


def ptt_key_reads() -> dict[str, bool | None]:
    """Every source's current reading for the dictation key (True = down,
    None = unreadable)."""
    return {source: _read_source(source) for source in KEY_SOURCES}


def down_sources(
    reads: dict[str, bool | None], exclude: frozenset[str] | set[str] = frozenset()
) -> list[str]:
    """Sources that read "down", most specific first — call while the key is
    known to be held. Empty if no source can see the key (watchdog can't arm)."""
    return [s for s in KEY_SOURCES if reads.get(s) is True and s not in exclude]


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
    1. The dictation key (hold to talk; double-tap for hands-free)
    2. Global hotkeys: ⌃⌥S (speak), ⌃⌥V (paste the last dictation)

    Every callback runs on pynput's event-tap thread and must return at once.
    """

    def __init__(
        self,
        on_ptt_down: Callable[[], None],
        on_ptt_up: Callable[[], None],
        on_speak: Callable[[], None],
        on_ptt_cancel: Callable[[str], None] | None = None,
        on_ptt_command: Callable[[], None] | None = None,
        on_ptt_latch: Callable[[], None] | None = None,
        on_paste_last: Callable[[], None] | None = None,
    ) -> None:
        self._on_ptt_down = on_ptt_down
        self._on_ptt_up = on_ptt_up
        self._on_speak = on_speak
        self._on_ptt_cancel = on_ptt_cancel
        self._on_ptt_command = on_ptt_command
        self._on_ptt_latch = on_ptt_latch
        self._on_paste_last = on_paste_last
        # Whether a double-tap starts a hands-free recording (config).
        self.hands_free = True
        self._ptt_active = False  # a recording belongs to the key right now
        self._ptt_pressed_at = 0.0
        self._ptt_cancelled = False
        self._last_tap_at = 0.0  # release time of the last clean tap
        self._second_tap = False  # this press came right after a tap
        self._latched = False  # hands-free recording in progress, key up
        self._swallow_release = False  # the release of the tap that ended it
        self._ptt_listener: keyboard.Listener | None = None
        self._speak_listener: keyboard.GlobalHotKeys | None = None

    def _call(self, name: str, fn, *args) -> None:
        if fn is None:
            return
        try:
            fn(*args)
        except Exception as e:  # noqa: BLE001
            print(f"[hotkeys] {name} error: {e}", flush=True)

    def _on_press(self, key, injected: bool = False) -> None:
        now = time.monotonic()
        if key == _spec.key:
            if injected:
                return
            if self._latched:
                # The tap that ends a hands-free recording.
                self._latched = False
                self._ptt_active = False
                self._swallow_release = True
                self._call("on_ptt_up", self._on_ptt_up)
            elif not self._ptt_active:
                self._ptt_active = True
                self._ptt_pressed_at = now
                self._ptt_cancelled = False
                self._second_tap = (
                    self.hands_free and now - self._last_tap_at <= DOUBLE_TAP_GAP_SECONDS
                )
                self._call("on_ptt_down", self._on_ptt_down)
            return
        if not self._ptt_active or self._ptt_cancelled:
            return
        if key == keyboard.Key.shift_r and not injected:
            # Right Shift during the hold: this recording is a Command Mode
            # instruction for the selected text, not dictation.
            self._call("on_ptt_command", self._on_ptt_command)
            return
        if self._on_ptt_cancel is None:
            return
        reason = cancel_reason(key, now - self._ptt_pressed_at, injected)
        if reason is not None:
            self._ptt_cancelled = True  # once per press; key-up then no-ops
            if self._latched:
                # Nothing is held, so there is no key-up to wait for.
                self._latched = False
                self._ptt_active = False
            self._call("on_ptt_cancel", self._on_ptt_cancel, reason)

    def _on_release(self, key, injected: bool = False) -> None:
        if key != _spec.key or injected:
            return
        if self._swallow_release:
            self._swallow_release = False
            return
        if not self._ptt_active or self._latched:
            return
        now = time.monotonic()
        clean_tap = (
            now - self._ptt_pressed_at <= TAP_MAX_SECONDS and not self._ptt_cancelled
        )
        if self._second_tap and clean_tap:
            # Double-tap: keep recording with the key up until the next tap.
            self._second_tap = False
            self._latched = True
            self._last_tap_at = 0.0
            self._call("on_ptt_latch", self._on_ptt_latch)
            return
        self._ptt_active = False
        self._second_tap = False
        self._last_tap_at = now if clean_tap else 0.0
        self._call("on_ptt_up", self._on_ptt_up)

    def reset_ptt(self) -> None:
        """Forget the current press or hands-free recording (a key-up that
        never arrived, or a recording the app ended itself), so the next
        press starts a new one."""
        self._ptt_active = False
        self._latched = False
        self._swallow_release = False
        self._second_tap = False

    def start(self) -> None:
        _warm_ax_trust()
        ptt_key_reads()  # import Quartz now, not lazily on a hot path
        self._ptt_listener = keyboard.Listener(
            on_press=self._on_press, on_release=self._on_release
        )
        self._ptt_listener.start()
        self._speak_listener = keyboard.GlobalHotKeys(
            {
                "<ctrl>+<alt>+s": lambda: self._call("on_speak", self._on_speak),
                "<ctrl>+<alt>+v": lambda: self._call("on_paste_last", self._on_paste_last),
            }
        )
        self._speak_listener.start()

    def stop(self) -> None:
        if self._ptt_listener is not None:
            self._ptt_listener.stop()
        if self._speak_listener is not None:
            self._speak_listener.stop()
