"""The Flow Bar: a small floating pill at the bottom of the screen that shows
what dictation is doing — a live mic-level waveform while listening, the words
whisper currently hears, a spinner while transcribing, and errors in place.

It never takes focus or clicks (nonactivating, click-through panel), joins
every Space, floats over full-screen apps, and by default is excluded from
screen capture so it doesn't appear in screen shares or recordings.

Threading: every public method may be called from any thread; the work is
marshalled to the main thread with AppHelper.callAfter. An overlay failure is
logged and swallowed — it must never break a dictation.
"""

from __future__ import annotations

import math
import time
from collections.abc import Callable

import objc
from AppKit import (
    NSBackingStoreBuffered,
    NSBezierPath,
    NSColor,
    NSFont,
    NSFontAttributeName,
    NSForegroundColorAttributeName,
    NSMakeRect,
    NSPanel,
    NSScreen,
    NSString,
    NSView,
)
from Foundation import NSTimer
from PyObjCTools import AppHelper

# AppKit constants by value: stable across macOS versions, and it keeps this
# module importable in tests that stub out drawing.
_STYLE_BORDERLESS = 0
_STYLE_NONACTIVATING_PANEL = 1 << 7
_STATUS_WINDOW_LEVEL = 25
_BEHAVIOR_ALL_SPACES = 1 << 0
_BEHAVIOR_STATIONARY = 1 << 4
_BEHAVIOR_IGNORES_CYCLE = 1 << 6
_BEHAVIOR_FULLSCREEN_AUX = 1 << 8
_SHARING_NONE = 0
_SHARING_READ_ONLY = 1

HEIGHT = 36.0
MIN_WIDTH = 96.0
MAX_WIDTH = 560.0
BOTTOM_MARGIN = 28.0
PAD = 14.0
FONT_SIZE = 13.0

BARS = 12
BAR_WIDTH = 3.0
BAR_GAP = 3.0
BAR_MIN = 3.0
WAVE_WIDTH = BARS * BAR_WIDTH + (BARS - 1) * BAR_GAP

FPS = 30.0
# Speech sits around 0.02–0.2 RMS; this maps normal talking to most of the
# bar height. The exponent lifts quiet speech so the bars visibly move.
LEVEL_GAIN = 7.0
LEVEL_CURVE = 0.6
LEVEL_DECAY = 0.82

DONE_SECONDS = 0.7
MESSAGE_SECONDS = 1.4
NOTICE_SECONDS = 3.0
ERROR_SECONDS = 5.0


def bar_height(level: float, max_height: float) -> float:
    """Height of one waveform bar for an RMS mic level (0..1)."""
    norm = min(1.0, max(0.0, level) * LEVEL_GAIN) ** LEVEL_CURVE
    return BAR_MIN + norm * (max_height - BAR_MIN)


def fit_tail(text: str, max_width: float, measure: Callable[[str], float]) -> str:
    """The end of `text` that fits in `max_width`, cut at a word boundary and
    prefixed with "…" when the start was dropped. Dictation grows at the end,
    so the newest words are the ones worth showing."""
    text = " ".join(text.split())
    if not text or measure(text) <= max_width:
        return text
    words = text.split(" ")
    if len(words) > 1:
        # Drop leading words until the rest fits (binary search on the cut).
        lo, hi = 1, len(words) - 1
        while lo < hi:
            mid = (lo + hi) // 2
            if measure("… " + " ".join(words[mid:])) <= max_width:
                hi = mid
            else:
                lo = mid + 1
        candidate = "… " + " ".join(words[lo:])
        if measure(candidate) <= max_width:
            return candidate
    # A single word wider than the pill: keep its tail, character by character.
    word = words[-1]
    while len(word) > 1 and measure("…" + word) > max_width:
        word = word[1:]
    return "…" + word


class _PillView(NSView):
    """Draws the pill for the controller's current state. No logic here."""

    def initWithFrame_(self, frame):
        self = objc.super(_PillView, self).initWithFrame_(frame)  # noqa: PLW0642
        if self is None:
            return None
        self.mode = "hidden"  # listening | busy | done | message | notice | error
        self.levels = [0.0] * BARS
        self.text = ""
        self.phase = 0.0
        return self

    def isOpaque(self):
        return False

    def _attrs(self, alpha: float = 1.0):
        # Dark text on the yellow notice pill, white everywhere else.
        white = 0.0 if self.mode == "notice" else 1.0
        return {
            NSFontAttributeName: NSFont.systemFontOfSize_(FONT_SIZE),
            NSForegroundColorAttributeName: NSColor.colorWithWhite_alpha_(white, alpha),
        }

    def text_width(self, text: str, alpha: float = 1.0) -> float:
        return NSString.stringWithString_(text).sizeWithAttributes_(self._attrs(alpha)).width

    def _draw_text(self, text: str, x: float, alpha: float = 1.0) -> None:
        s = NSString.stringWithString_(text)
        size = s.sizeWithAttributes_(self._attrs(alpha))
        y = (self.bounds().size.height - size.height) / 2.0
        s.drawAtPoint_withAttributes_((x, y), self._attrs(alpha))

    def content_width(self) -> float:
        """Width of what the current mode draws, without the side padding."""
        if self.mode == "listening":
            width = WAVE_WIDTH
            if self.text:
                width += 10.0 + self.text_width(self.text)
            return width
        if self.mode == "busy":
            width = 3 * 11.0 - 5.0
            if self.text:
                width += 11.0 + self.text_width(self.text)
            return width
        return self.text_width(self.text)

    def drawRect_(self, _rect):
        bounds = self.bounds()
        w, h = bounds.size.width, bounds.size.height
        pill = NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(
            NSMakeRect(0.5, 0.5, w - 1.0, h - 1.0), h / 2.0, h / 2.0
        )
        if self.mode == "error":
            NSColor.colorWithCalibratedRed_green_blue_alpha_(0.72, 0.12, 0.12, 0.96).setFill()
        elif self.mode == "notice":
            NSColor.colorWithCalibratedRed_green_blue_alpha_(0.98, 0.80, 0.18, 0.97).setFill()
        else:
            NSColor.colorWithCalibratedWhite_alpha_(0.08, 0.90).setFill()
        pill.fill()
        NSColor.colorWithWhite_alpha_(1.0, 0.16).setStroke()
        pill.setLineWidth_(1.0)
        pill.stroke()

        # Content is centered, so short states sit in the middle of the pill.
        x = max(PAD, (w - self.content_width()) / 2.0)
        if self.mode == "listening":
            NSColor.whiteColor().setFill()
            for level in self.levels:
                bh = bar_height(level, h - 14.0)
                bar = NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(
                    NSMakeRect(x, (h - bh) / 2.0, BAR_WIDTH, bh),
                    BAR_WIDTH / 2.0,
                    BAR_WIDTH / 2.0,
                )
                bar.fill()
                x += BAR_WIDTH + BAR_GAP
            if self.text:
                self._draw_text(self.text, x + 7.0, alpha=0.92)
        elif self.mode == "busy":
            # Three dots pulsing in sequence.
            for i in range(3):
                pulse = 0.5 + 0.5 * math.sin(self.phase * 2.0 * math.pi - i * 0.9)
                NSColor.colorWithWhite_alpha_(1.0, 0.35 + 0.65 * pulse).setFill()
                d = 6.0
                NSBezierPath.bezierPathWithOvalInRect_(
                    NSMakeRect(x + i * 11.0, (h - d) / 2.0, d, d)
                ).fill()
            if self.text:
                self._draw_text(self.text, x + 3 * 11.0 + 6.0, alpha=0.75)
        else:  # done | message | notice | error: text only
            self._draw_text(self.text, x)


class Overlay:
    def __init__(self, hidden_from_capture: bool = True, enabled: bool = True) -> None:
        self.enabled = enabled
        self._hidden_from_capture = hidden_from_capture
        self._panel = None
        self._view: _PillView | None = None
        self._timer = None
        self._level_fn: Callable[[], float] | None = None
        self._hide_at: float | None = None
        self._ticks = 0
        self._failed = False

    # ---------- public API (any thread) ----------

    def show_listening(self, level_fn: Callable[[], float]) -> None:
        """Waveform driven by `level_fn()` (RMS 0..1), polled on the main thread."""
        self._post(self._set, "listening", "", level_fn, None)

    def set_preview(self, text: str) -> None:
        """Words heard so far, shown next to the waveform while listening."""
        self._post(self._set_preview, text)

    def show_busy(self, text: str = "") -> None:
        self._post(self._set, "busy", text, None, None)

    def show_done(self) -> None:
        self._post(self._set, "done", "✓", None, DONE_SECONDS)

    def show_message(self, text: str, seconds: float = MESSAGE_SECONDS) -> None:
        self._post(self._set, "message", text, None, seconds)

    def show_notice(self, text: str, seconds: float = NOTICE_SECONDS) -> None:
        """Yellow pill: it worked, but in a reduced way worth knowing about."""
        self._post(self._set, "notice", text, None, seconds)

    def show_error(self, text: str, seconds: float = ERROR_SECONDS) -> None:
        self._post(self._set, "error", f"⚠ {text}", None, seconds)

    def hide(self) -> None:
        self._post(self._hide)

    def settle(self) -> None:
        """Hide if still listening or busy. Call when a flow ends: the result
        states (done/message/error) hide themselves, and this catches a flow
        that ended without reaching one."""
        self._post(self._settle)

    def set_enabled(self, enabled: bool) -> None:
        self.enabled = enabled
        if not enabled:
            self.hide()

    # ---------- main thread ----------

    def _post(self, fn, *args) -> None:
        AppHelper.callAfter(self._guarded, fn, *args)

    def _guarded(self, fn, *args) -> None:
        if self._failed:
            return
        try:
            fn(*args)
        except Exception as e:  # noqa: BLE001
            # A broken overlay must not take dictation down with it.
            self._failed = True
            print(f"[overlay] disabled after error: {e}", flush=True)

    def _ensure_panel(self) -> None:
        if self._panel is not None:
            return
        rect = NSMakeRect(0, 0, MIN_WIDTH, HEIGHT)
        panel = NSPanel.alloc().initWithContentRect_styleMask_backing_defer_(
            rect,
            _STYLE_BORDERLESS | _STYLE_NONACTIVATING_PANEL,
            NSBackingStoreBuffered,
            False,
        )
        panel.setOpaque_(False)
        panel.setBackgroundColor_(NSColor.clearColor())
        panel.setHasShadow_(True)
        panel.setLevel_(_STATUS_WINDOW_LEVEL)
        panel.setIgnoresMouseEvents_(True)
        panel.setHidesOnDeactivate_(False)
        panel.setReleasedWhenClosed_(False)
        panel.setCollectionBehavior_(
            _BEHAVIOR_ALL_SPACES
            | _BEHAVIOR_STATIONARY
            | _BEHAVIOR_IGNORES_CYCLE
            | _BEHAVIOR_FULLSCREEN_AUX
        )
        panel.setSharingType_(
            _SHARING_NONE if self._hidden_from_capture else _SHARING_READ_ONLY
        )
        view = _PillView.alloc().initWithFrame_(rect)
        panel.setContentView_(view)
        self._panel, self._view = panel, view

    def _set(self, mode, text, level_fn, hide_after) -> None:
        if not self.enabled:
            return
        self._ensure_panel()
        view = self._view
        if mode == "listening" and view.mode != "listening":
            view.levels = [0.0] * BARS
        view.mode = mode
        view.text = text
        self._level_fn = level_fn
        self._hide_at = None if hide_after is None else time.monotonic() + hide_after
        self._layout()
        self._panel.orderFrontRegardless()
        self._start_timer()

    def _set_preview(self, text: str) -> None:
        view = self._view
        if view is None or view.mode != "listening":
            return
        view.text = fit_tail(
            text, MAX_WIDTH - 2 * PAD - WAVE_WIDTH - 10.0, view.text_width
        )
        self._layout()

    def _hide(self) -> None:
        self._stop_timer()
        self._level_fn = None
        self._hide_at = None
        if self._view is not None:
            self._view.mode = "hidden"
        if self._panel is not None:
            self._panel.orderOut_(None)

    def _settle(self) -> None:
        if self._view is not None and self._view.mode in ("listening", "busy"):
            self._hide()

    def _content_width(self) -> float:
        view = self._view
        if view.mode not in ("listening", "busy"):
            view.text = fit_tail(view.text, MAX_WIDTH - 2 * PAD, view.text_width)
        width = 2 * PAD + view.content_width()
        return max(MIN_WIDTH, min(MAX_WIDTH, math.ceil(width)))

    def _layout(self) -> None:
        """Size the pill to its content, centered at the bottom of the screen
        that has keyboard focus."""
        width = self._content_width()
        screen = NSScreen.mainScreen() or NSScreen.screens()[0]
        area = screen.visibleFrame()
        x = area.origin.x + (area.size.width - width) / 2.0
        y = area.origin.y + BOTTOM_MARGIN
        self._panel.setFrame_display_(NSMakeRect(round(x), round(y), width, HEIGHT), True)
        self._view.setNeedsDisplay_(True)

    def _start_timer(self) -> None:
        if self._timer is None:
            self._timer = NSTimer.scheduledTimerWithTimeInterval_repeats_block_(
                1.0 / FPS, True, lambda _t: self._guarded(self._tick)
            )

    def _stop_timer(self) -> None:
        if self._timer is not None:
            self._timer.invalidate()
            self._timer = None

    def _tick(self) -> None:
        view = self._view
        if self._hide_at is not None and time.monotonic() >= self._hide_at:
            self._hide()
            return
        if view.mode == "listening" and self._level_fn is not None:
            level = float(self._level_fn())
            self._ticks += 1
            if self._ticks % 2:
                # Newest bar on the right. It starts from the decayed previous
                # bar so the wave trails off instead of flickering.
                decayed = view.levels[-1] * LEVEL_DECAY
                view.levels = view.levels[1:] + [max(level, decayed)]
            else:
                # Between scroll steps the newest bar keeps tracking the mic.
                view.levels[-1] = max(level, view.levels[-1])
            view.setNeedsDisplay_(True)
        elif view.mode == "busy":
            view.phase = (view.phase + 1.0 / FPS) % 1.0
            view.setNeedsDisplay_(True)
