from voicebar.hotkeys import KEY_SOURCES, down_sources, right_option_reads


def test_every_down_source_is_armed_most_specific_first():
    reads = {"session-alt": True, "hid-key": True, "session-key": True, "hid-flag": False}
    assert down_sources(reads) == ["hid-key", "session-key", "session-alt"]


def test_up_and_unreadable_sources_are_not_armed():
    # David's Mac, 2026-12-03: the HID key state read "up" on every press.
    reads = {"hid-key": False, "session-key": None, "hid-flag": False,
             "session-flag": False, "session-alt": True}
    assert down_sources(reads) == ["session-alt"]


def test_sources_caught_flipping_after_typing_are_excluded():
    reads = dict.fromkeys(KEY_SOURCES, True)
    assert down_sources(reads, exclude={"session-flag", "session-alt"}) == [
        "hid-key", "session-key", "hid-flag"]


def test_no_source_sees_the_key():
    assert down_sources(dict.fromkeys(KEY_SOURCES, False)) == []
    assert down_sources({}) == []


def test_live_reads_cover_every_source():
    reads = right_option_reads()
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
