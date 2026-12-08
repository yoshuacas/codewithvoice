from voicebar import app


def test_healthy_states_need_no_action():
    assert app.stuck_action("idle", 99999, None) is None
    assert app.stuck_action("starting", 5, None) is None
    assert app.stuck_action("finishing", 60, "hid-key") is None
    # A watched recording may run as long as the key is held.
    assert app.stuck_action("recording", 99999, "hid-key") is None


def test_stuck_open_and_stuck_transcribe_restart():
    assert app.stuck_action("starting", app.STUCK_STARTING_SECONDS + 1, None) == "restart-starting"
    assert app.stuck_action("finishing", app.STUCK_FINISHING_SECONDS + 1, None) == "restart-finishing"


def test_unwatched_recording_is_capped():
    limit = app.UNWATCHED_RECORDING_MAX_SECONDS
    assert app.stuck_action("recording", limit - 1, None) is None
    assert app.stuck_action("recording", limit + 1, None) == "stop-recording"


def test_wav_seconds():
    assert app._wav_seconds(b"") == 0.0
    assert app._wav_seconds(b"\0" * (44 + 2 * 16000)) == 1.0
