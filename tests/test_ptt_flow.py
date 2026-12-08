"""The PTT state machine in app.py, driven with fakes (no mic, model, or UI)."""

import threading
import time

import pytest

from voicebar import app as app_mod


class Anything:
    """Accepts any call; stands in for the overlay, hotkeys, ducker."""

    def __init__(self, **attrs):
        self.__dict__.update(attrs)

    def __getattr__(self, name):
        return lambda *a, **k: None


class FakeRecorder:
    wedged = False
    clipped = False
    level = 0.0

    def __init__(self, open_seconds=0.05):
        self.starts = 0
        self.stops = 0
        self.open_seconds = open_seconds

    def start(self):
        time.sleep(self.open_seconds)  # opening the mic takes a moment
        self.starts += 1

    def stop(self):
        self.stops += 1
        # 2 s of audio once anything was recorded on purpose; the WAV header
        # is 44 bytes and the body 2 bytes per sample.
        return b"\0" * (44 + 2 * 16000 * 2)


@pytest.fixture
def app(monkeypatch):
    a = app_mod.VoiceBarApp.__new__(app_mod.VoiceBarApp)
    a.config = {"live_typing": False, "history": False}
    a.recorder = FakeRecorder()
    a.overlay = Anything(enabled=False)
    a._hotkeys = Anything()
    a._ducker = Anything()
    a._engine_lock = threading.Lock()
    a._ptt_lock = threading.Lock()
    a._ptt_state = "idle"
    a._ptt_state_since = time.monotonic()
    a._ptt_gen = 0
    a._ptt_key_source = None
    a._ptt_release_pending = a._ptt_cancel_pending = False
    a._ptt_command = a._typed_any = a._ptt_latched = a._ptt_press_pending = False
    a._typing_active = False
    a._typing_seq = 0
    a._unreliable_key_sources = set()
    a._streamer = None
    a._interview = None
    a._engines_ready = True
    a._mic_error = False
    a._ai_error = None
    a._restarting = False
    a._load_seconds = 1.0
    a.transcribed = []
    for name in ("_set_title", "_set_status", "_play_cue", "_flash_title"):
        monkeypatch.setattr(app_mod.VoiceBarApp, name, lambda self, *a, **k: None)
    monkeypatch.setattr(
        app_mod.VoiceBarApp,
        "_asr_and_inject",
        lambda self, wav, clipped, streamer: self.transcribed.append(len(wav)),
    )
    # No key is physically held in a test.
    monkeypatch.setattr(app_mod, "ptt_key_reads", lambda: {})
    monkeypatch.setattr(app_mod.asr, "last_run", time.monotonic())
    return a


def wait_for(predicate, timeout=3.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if predicate():
            return True
        time.sleep(0.01)
    return False


def test_hold_and_release_transcribes_once(app):
    app._on_ptt_down()
    assert wait_for(lambda: app._ptt_state == "recording")
    app._on_ptt_up()
    assert wait_for(lambda: app._ptt_state == "idle")
    assert app.recorder.starts == 1 and len(app.transcribed) == 1


def test_double_tap_starts_a_hands_free_recording(app):
    # First tap: released while the mic is still opening.
    app._on_ptt_down()
    app._on_ptt_up()
    # Second tap arrives before the first recording has been torn down.
    app._on_ptt_down()
    assert app._ptt_press_pending
    app._on_ptt_latch()
    assert wait_for(lambda: app._ptt_state == "recording" and app.recorder.starts == 2)
    assert app._ptt_latched and app._ptt_key_source is None
    time.sleep(0.5)  # no key is held, yet nothing stops it
    assert app._ptt_state == "recording"
    app._on_ptt_up()  # the tap that ends it
    assert wait_for(lambda: app._ptt_state == "idle")
    assert len(app.transcribed) == 2  # the first tap's (fake) audio, then the dictation


def test_a_queued_press_released_before_it_starts_records_nothing(app):
    app._on_ptt_down()
    app._on_ptt_up()
    app._on_ptt_down()  # queued
    app._on_ptt_up()  # ...and released before the first one finished
    assert wait_for(lambda: app._ptt_state == "idle" and app.recorder.stops == 1)
    time.sleep(0.2)
    assert app.recorder.starts == 1 and not app._ptt_press_pending


def test_a_queued_press_that_is_cancelled_records_nothing(app):
    app._on_ptt_down()
    app._on_ptt_up()
    app._on_ptt_down()
    app._on_ptt_cancel("shortcut")
    assert wait_for(lambda: app._ptt_state == "idle" and app.recorder.stops == 1)
    time.sleep(0.2)
    assert app.recorder.starts == 1


def test_a_new_press_clears_an_old_latch(app):
    app._ptt_latched = True
    app._on_ptt_down()
    assert wait_for(lambda: app._ptt_state == "recording")
    assert not app._ptt_latched
    app._on_ptt_up()
    assert wait_for(lambda: app._ptt_state == "idle")


def test_escape_cancels_a_hands_free_recording(app):
    app._on_ptt_down()
    app._on_ptt_latch()
    assert wait_for(lambda: app._ptt_state == "recording")
    app._on_ptt_cancel("esc")
    assert wait_for(lambda: app._ptt_state == "idle")
    assert app.transcribed == []
