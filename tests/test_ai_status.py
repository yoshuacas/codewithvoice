"""The yellow "AI unavailable" state, on an app object built without __init__
(no menu bar, hotkeys, or models)."""

import threading

from voicebar import app as app_mod


def make_app():
    a = app_mod.VoiceBarApp.__new__(app_mod.VoiceBarApp)
    a._ai_error = None
    a._ptt_lock = threading.Lock()
    a._ptt_state = "idle"
    a._engines_ready = True
    a._interview = None
    a._load_seconds = 11.0
    a.titles, a.statuses = [], []
    a._set_status = a.statuses.append
    # Keep _set_title's idle-icon mapping, capture the result.
    a._post_title = a.titles.append
    return a


def set_title(a, title):
    a.titles.append(a._idle_icon() if title == app_mod.ICON_IDLE else title)


def test_failure_turns_the_idle_icon_yellow_and_explains_in_status(monkeypatch):
    a = make_app()
    monkeypatch.setattr(app_mod.VoiceBarApp, "_set_title", set_title)
    a._set_ai_error("timed out after 4s")
    assert a.titles[-1] == app_mod.ICON_AI_DOWN
    assert "AI unavailable" in a.statuses[-1] and "timed out after 4s" in a.statuses[-1]
    assert a._idle_icon() == app_mod.ICON_AI_DOWN


def test_recovery_restores_the_normal_icon_and_status(monkeypatch):
    a = make_app()
    monkeypatch.setattr(app_mod.VoiceBarApp, "_set_title", set_title)
    a._set_ai_error("no credentials")
    a._set_ai_error(None)
    assert a.titles[-1] == app_mod.ICON_IDLE
    assert a.statuses[-1].startswith("Status: ready")


def test_repeating_the_same_state_changes_nothing(monkeypatch):
    a = make_app()
    monkeypatch.setattr(app_mod.VoiceBarApp, "_set_title", set_title)
    a._set_ai_error(None)
    assert a.titles == [] and a.statuses == []


def test_icon_is_not_touched_mid_dictation(monkeypatch):
    a = make_app()
    monkeypatch.setattr(app_mod.VoiceBarApp, "_set_title", set_title)
    a._ptt_state = "recording"
    a._set_ai_error("network error")
    assert a.titles == []  # the recording icon stays; yellow shows once idle
    assert a._idle_icon() == app_mod.ICON_AI_DOWN
