from voicebar.hotkeys import KEY_SOURCES, down_sources, ptt_key_reads


def test_every_down_source_is_armed_most_specific_first():
    reads = {"session-mod": True, "hid-key": True, "session-key": True, "hid-flag": False}
    assert down_sources(reads) == ["hid-key", "session-key", "session-mod"]


def test_up_and_unreadable_sources_are_not_armed():
    # David's Mac, 2026-12-03: the HID key state read "up" on every press.
    reads = {"hid-key": False, "session-key": None, "hid-flag": False,
             "session-flag": False, "session-mod": True}
    assert down_sources(reads) == ["session-mod"]


def test_sources_caught_flipping_after_typing_are_excluded():
    reads = dict.fromkeys(KEY_SOURCES, True)
    assert down_sources(reads, exclude={"session-flag", "session-mod"}) == [
        "hid-key", "session-key", "hid-flag"]


def test_no_source_sees_the_key():
    assert down_sources(dict.fromkeys(KEY_SOURCES, False)) == []
    assert down_sources({}) == []


def test_live_reads_cover_every_source():
    reads = ptt_key_reads()
    assert set(reads) == set(KEY_SOURCES)
    assert all(v in (True, False, None) for v in reads.values())


# ---------- cancel_reason: Right Option used as a modifier ----------

from pynput import keyboard  # noqa: E402

from voicebar.hotkeys import cancel_reason  # noqa: E402

LETTER = keyboard.KeyCode.from_char("e")


def test_a_key_right_after_the_press_is_a_shortcut():
    assert cancel_reason(LETTER, 0.2, injected=False) == "shortcut"
    assert cancel_reason(keyboard.Key.left, 0.9, injected=False) == "shortcut"


def test_a_key_later_in_a_dictation_does_not_cancel():
    assert cancel_reason(LETTER, 3.0, injected=False) is None


def test_escape_cancels_at_any_time():
    assert cancel_reason(keyboard.Key.esc, 0.1, injected=False) == "esc"
    assert cancel_reason(keyboard.Key.esc, 30.0, injected=False) == "esc"


def test_our_own_typing_and_other_modifiers_never_cancel():
    assert cancel_reason(LETTER, 0.2, injected=True) is None
    assert cancel_reason(keyboard.Key.esc, 0.2, injected=True) is None
    assert cancel_reason(keyboard.Key.shift, 0.2, injected=False) is None
    assert cancel_reason(keyboard.Key.cmd, 0.2, injected=False) is None


# ---------- Command Mode chord ----------


def test_right_shift_during_the_hold_signals_command_mode_not_cancel():
    from voicebar.hotkeys import HotkeyManager

    events = []
    m = HotkeyManager(
        lambda: events.append("down"),
        lambda: events.append("up"),
        lambda: None,
        on_ptt_cancel=lambda r: events.append(f"cancel:{r}"),
        on_ptt_command=lambda: events.append("command"),
    )
    m._on_press(keyboard.Key.shift_r)  # not holding Right Option: ignored
    m._on_press(keyboard.Key.alt_r)
    m._on_press(keyboard.Key.shift_r)
    m._on_press(keyboard.Key.shift_r, True)  # injected: ignored
    m._on_release(keyboard.Key.alt_r)
    assert events == ["down", "command", "up"]


# ---------- hands-free double-tap, key choice ----------

import pytest  # noqa: E402

from voicebar import hotkeys  # noqa: E402
from voicebar.hotkeys import HotkeyManager  # noqa: E402

K = keyboard.Key


@pytest.fixture
def mgr(monkeypatch):
    """A manager with a controllable clock; `m.at(t)` sets the time."""
    clock = {"t": 100.0}
    monkeypatch.setattr(hotkeys.time, "monotonic", lambda: clock["t"])
    events = []
    m = HotkeyManager(
        lambda: events.append("down"),
        lambda: events.append("up"),
        lambda: None,
        on_ptt_cancel=lambda r: events.append(f"cancel:{r}"),
        on_ptt_latch=lambda: events.append("latch"),
    )
    m.events = events
    m.at = lambda t: clock.update(t=100.0 + t)
    monkeypatch.setattr(hotkeys, "_spec", hotkeys.PTT_KEYS["alt_r"])
    return m


def tap(m, start, hold=0.1, key=K.alt_r):
    m.at(start)
    m._on_press(key)
    m.at(start + hold)
    m._on_release(key)


def test_hold_to_talk_is_unchanged(mgr):
    mgr.at(0)
    mgr._on_press(K.alt_r)
    mgr.at(5)
    mgr._on_release(K.alt_r)
    assert mgr.events == ["down", "up"]


def test_double_tap_latches_and_the_next_tap_stops(mgr):
    tap(mgr, 0.0)  # first tap: a normal (empty) recording
    tap(mgr, 0.3)  # second tap within the gap: hands-free
    assert mgr.events == ["down", "up", "down", "latch"]
    tap(mgr, 20.0)  # third tap ends it; its release is swallowed
    assert mgr.events == ["down", "up", "down", "latch", "up"]
    tap(mgr, 60.0)  # and the key works normally again
    assert mgr.events[-2:] == ["down", "up"]


def test_two_slow_taps_do_not_latch(mgr):
    tap(mgr, 0.0)
    tap(mgr, 1.0)
    assert mgr.events == ["down", "up", "down", "up"]


def test_second_press_held_is_ordinary_push_to_talk(mgr):
    tap(mgr, 0.0)
    tap(mgr, 0.3, hold=3.0)
    assert mgr.events == ["down", "up", "down", "up"]


def test_a_shortcut_is_not_a_tap(mgr):
    mgr.at(0.0)
    mgr._on_press(K.alt_r)
    mgr._on_press(K.left)  # Option+arrow: cancels, and doesn't count as a tap
    mgr.at(0.1)
    mgr._on_release(K.alt_r)
    tap(mgr, 0.3)
    assert "latch" not in mgr.events


def test_escape_ends_a_hands_free_recording(mgr):
    tap(mgr, 0.0)
    tap(mgr, 0.3)
    mgr.at(10.0)
    mgr._on_press(K.esc)
    assert mgr.events[-1] == "cancel:esc"
    tap(mgr, 30.0)  # the key starts a fresh recording afterwards
    assert mgr.events[-2:] == ["down", "up"]


def test_hands_free_can_be_turned_off(mgr):
    mgr.hands_free = False
    tap(mgr, 0.0)
    tap(mgr, 0.3)
    assert mgr.events == ["down", "up", "down", "up"]


def test_reset_clears_a_latch(mgr):
    tap(mgr, 0.0)
    tap(mgr, 0.3)
    mgr.reset_ptt()
    tap(mgr, 30.0)
    assert mgr.events[-2:] == ["down", "up"]


def test_another_key_can_be_the_dictation_key(mgr, monkeypatch):
    hotkeys.set_ptt_key("cmd_r")
    try:
        tap(mgr, 0.0, key=K.alt_r)  # Right Option no longer dictates
        assert mgr.events == []
        tap(mgr, 1.0, hold=2.0, key=K.cmd_r)
        assert mgr.events == ["down", "up"]
        assert hotkeys.ptt_key().label == "Right Command"
        # F-keys are not modifiers: only the key-state sources apply.
        hotkeys.set_ptt_key("f13")
        reads = hotkeys.ptt_key_reads()
        assert reads["hid-flag"] is None and reads["session-mod"] is None
        hotkeys.set_ptt_key("no-such-key")
        assert hotkeys.ptt_key().name == "alt_r"
    finally:
        hotkeys.set_ptt_key("alt_r")
