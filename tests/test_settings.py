"""Settings validation, the app's apply_setting, and the window's API."""

import threading

import pytest

from voicebar import app as app_mod
from voicebar import history, settings_api
from voicebar.engine import asr
from voicebar.state import DEFAULT_CONFIG


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("live_typing", False),
        ("voice", "am_michael"),
        ("language", "auto"),
        ("language", "es"),
        ("asr_model", asr.DEFAULT_MODEL),
        ("input_device", None),
        ("input_device", "USB Mic"),
        ("ai_aws_profile", "bedrock"),
        ("ai_aws_region", "us-west-2"),
        ("history_days", 7),
        ("styles", {"com.apple.Notes": "off", "com.apple.mail": "casual"}),
    ],
)
def test_valid_settings(key, value):
    assert app_mod.validate_setting(key, value) is None


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("live_typing", "yes"),
        ("voice", "robot"),
        ("language", "klingon"),
        ("asr_model", "someone/else"),
        ("input_device", ""),
        ("ai_aws_region", "us east"),
        ("history_days", 0),
        ("history_days", True),
        ("history_days", 99999),
        ("styles", {"com.apple.Notes": "pirate"}),
        ("styles", ["x"]),
        ("not_a_setting", 1),
    ],
)
def test_invalid_settings_are_rejected(key, value):
    assert isinstance(app_mod.validate_setting(key, value), str)


class Overlay:
    def __init__(self):
        self.enabled = True

    def set_enabled(self, value):
        self.enabled = value


def make_app(monkeypatch):
    a = app_mod.VoiceBarApp.__new__(app_mod.VoiceBarApp)
    a.config = dict(DEFAULT_CONFIG)
    a.overlay = Overlay()
    a.recorder = type("R", (), {"device": None})()
    a._ai_error = None
    a._ptt_lock = threading.Lock()
    a.saved, a.synced = [], []
    monkeypatch.setattr(app_mod, "save_config", lambda cfg: a.saved.append(dict(cfg)))
    monkeypatch.setattr(app_mod.VoiceBarApp, "_sync_menu", lambda self: self.synced.append(1))
    return a


def test_apply_setting_saves_and_runs_side_effects(monkeypatch):
    a = make_app(monkeypatch)
    monkeypatch.setattr(asr, "LANGUAGE", "en")
    assert a.apply_setting("overlay", False) is None
    assert a.overlay.enabled is False and a.saved[-1]["overlay"] is False
    assert a.apply_setting("language", "auto") is None
    assert asr.LANGUAGE is None
    assert a.apply_setting("language", "es") is None
    assert asr.LANGUAGE == "es"
    assert a.apply_setting("input_device", "USB Mic") is None
    assert a.recorder.device == "USB Mic"
    assert len(a.synced) == 4


def test_apply_setting_rejects_bad_values_without_saving(monkeypatch):
    a = make_app(monkeypatch)
    assert "Unknown voice" in a.apply_setting("voice", "robot")
    assert a.config["voice"] == DEFAULT_CONFIG["voice"]
    assert a.saved == [] and a.synced == []


def test_turning_ai_off_clears_the_unavailable_state(monkeypatch):
    a = make_app(monkeypatch)
    cleared = []
    monkeypatch.setattr(app_mod.VoiceBarApp, "_set_ai_error", lambda self, e: cleared.append(e))
    a.config.update(ai_edit=True, command_mode=False)
    assert a.apply_setting("ai_edit", False) is None
    assert cleared == [None]


# ---------- the settings window's API, with a fake app ----------


class FakeApp:
    def __init__(self):
        self.config = dict(DEFAULT_CONFIG)

    def apply_setting(self, key, value):
        error = app_mod.validate_setting(key, value)
        if error is None:
            self.config[key] = value
        return error

    def settings_state(self):
        return {"config": dict(self.config)}


@pytest.fixture
def api(tmp_path, monkeypatch):
    db = tmp_path / "h.db"
    for name in ("search", "delete", "clear", "stats", "add"):
        fn = getattr(history, name)
        monkeypatch.setattr(history, name, lambda *a, _fn=fn, **k: _fn(*a, path=db, **k))
    files = {kind: (tmp_path / f"{kind}.txt", tpl) for kind, (_p, tpl) in settings_api.FILES.items()}
    return settings_api.SettingsAPI(FakeApp(), files=files)


def ask(api, method, **params):
    replies = []
    api.call(method, params, replies.append)
    assert len(replies) == 1
    return replies[0]


def test_state_includes_files_permissions_and_stats(api):
    state = ask(api, "state")["state"]
    assert state["files"]["vocabulary"].startswith("# CodeWithVoice vocabulary")  # template
    assert set(state["permissions"]) == {"microphone", "accessibility", "input_monitoring"}
    assert state["stats"]["count"] == 0


def test_set_returns_the_error_and_the_new_state(api):
    ok = ask(api, "set", key="sounds", value=True)
    assert ok["error"] is None and ok["state"]["config"]["sounds"] is True
    bad = ask(api, "set", key="voice", value="robot")
    assert "Unknown voice" in bad["error"]


def test_save_file_writes_and_state_reads_it_back(api):
    assert ask(api, "save_file", kind="dictionary", text="super base -> Supabase\n")["error"] is None
    assert ask(api, "state")["state"]["files"]["dictionary"] == "super base -> Supabase\n"
    assert "Unknown file" in ask(api, "save_file", kind="../etc/passwd", text="x")["error"]
    assert "too long" in ask(api, "save_file", kind="snippets", text="x" * 300_000)["error"]


def test_history_requests(api):
    history.add("hello world", seconds=1.0)
    history.add("ship the overlay", seconds=1.0)
    rows = ask(api, "history", query="overlay")["rows"]
    assert [r["final"] for r in rows] == ["ship the overlay"]
    ask(api, "history_delete", id=rows[0]["id"])
    assert len(ask(api, "history")["rows"]) == 1
    ask(api, "history_clear")
    assert ask(api, "history")["rows"] == []


def test_unknown_request_and_handler_errors_become_replies(api):
    assert "Unknown request" in ask(api, "launch_missiles")["error"]
    assert ask(api, "history_delete", id="not a number")["error"]


# ---------- Phase 5 settings ----------


def test_dictation_key_hands_free_and_ducking_settings(monkeypatch):
    from voicebar import hotkeys

    a = make_app(monkeypatch)
    resets = []
    a._hotkeys = type("H", (), {"hands_free": True, "reset_ptt": lambda self: resets.append(1)})()
    a._unreliable_key_sources = {"hid-flag"}
    a._ducker = type("D", (), {"restore": lambda self, wait=0.0: resets.append("restore")})()
    try:
        assert a.apply_setting("ptt_key", "cmd_r") is None
        assert hotkeys.ptt_key().name == "cmd_r"
        assert resets == [1] and a._unreliable_key_sources == set()
        assert "Unknown dictation key" in a.apply_setting("ptt_key", "space")
        assert a.apply_setting("hands_free", False) is None
        assert a._hotkeys.hands_free is False
        assert a.apply_setting("duck_audio", False) is None
        assert resets[-1] == "restore"
    finally:
        hotkeys.set_ptt_key("alt_r")
