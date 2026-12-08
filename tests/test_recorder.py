"""Recorder device handling, driven through a fake PortAudio.

No microphone or CoreAudio involved: `FakeSD` stands in for the sounddevice
module and `devices.signature` is replaced with a controllable value.
"""

from __future__ import annotations

import numpy as np
import pytest

from voicebar import playback, recorder
from voicebar.recorder import Recorder


class PortAudioError(Exception):
    pass


class FakeStream:
    def __init__(self, sd, samplerate, device, callback):
        self.sd, self.samplerate, self.device, self.callback = sd, samplerate, device, callback
        self.closed = False

    def start(self):
        # 0.3 s of steady sound in 10 ms blocks. With no startup gap the
        # recorder goes live after its 0.1 s probe, so 0.2 s is captured.
        block = self.samplerate // 100
        for _ in range(30):
            self.callback(np.full((block, 1), 0.1, dtype=np.float32), block, None, None)

    def stop(self):
        pass

    def close(self):
        self.closed = True


class FakeSD:
    """Just enough of sounddevice for Recorder: a device table, an open that
    can be made to fail, and init/terminate that count re-scans."""

    def __init__(self):
        self._initialized = 1
        self.rescans = 0
        self.stale = False  # every open fails until the next re-scan
        self.reject_16k: set[int] = set()
        self.opens: list[tuple[int, int | None]] = []  # (samplerate, device)
        self.table = [
            {"name": "Built-in Mic", "index": 0, "max_input_channels": 1, "default_samplerate": 48000.0},
            {"name": "Speakers", "index": 1, "max_input_channels": 0, "default_samplerate": 48000.0},
            {"name": "USB Mic", "index": 2, "max_input_channels": 1, "default_samplerate": 44100.0},
        ]

    def _terminate(self):
        self._initialized -= 1

    def _initialize(self):
        self._initialized += 1
        self.rescans += 1
        self.stale = False

    def query_devices(self, device=None, kind=None):
        if kind == "input":
            return self.table[0]
        if device is not None:
            return self.table[device]
        return list(self.table)

    def InputStream(self, samplerate, channels, dtype, callback, device=None):  # noqa: N802
        self.opens.append((samplerate, device))
        index = 0 if device is None else device
        if self.stale or (samplerate == 16000 and index in self.reject_16k):
            raise PortAudioError("Internal PortAudio error [PaErrorCode -9986]")
        return FakeStream(self, samplerate, device, callback)


@pytest.fixture
def sd(monkeypatch):
    fake = FakeSD()
    monkeypatch.setattr(recorder, "sd", fake)
    monkeypatch.setattr(recorder, "_any_wedged", False)
    monkeypatch.setattr(recorder, "_active_streams", 0)
    monkeypatch.setattr(recorder, "_scan_signature", ("sig", 1))
    monkeypatch.setattr(recorder, "_native_only", set())
    monkeypatch.setattr(recorder.devices, "signature", lambda: ("sig", 1))
    return fake


def test_healthy_open_records_and_closes(sd):
    r = Recorder()
    r.start()
    assert recorder._active_streams == 1
    assert r.stop()  # WAV bytes
    assert recorder._active_streams == 0
    assert sd.opens == [(16000, None)]
    assert sd.rescans == 0


def test_stale_device_list_is_rescanned_and_retried(sd):
    """The 2026-12-03 incident: both rates fail until PortAudio re-initializes."""
    sd.stale = True
    r = Recorder()
    r.start()
    assert sd.rescans == 1
    assert sd.opens == [(16000, None), (48000, None), (16000, None)]
    assert r.stop()
    assert not r.wedged


def test_device_change_rescans_before_opening(sd, monkeypatch):
    monkeypatch.setattr(recorder.devices, "signature", lambda: ("sig", 2))
    r = Recorder()
    r.start()
    assert sd.rescans == 1
    assert sd.opens == [(16000, None)]  # no failed attempt first
    assert not recorder.devices_changed()  # new signature remembered
    r.stop()


def test_rescan_skipped_while_playback_holds_the_lock(sd):
    sd.stale = True
    with playback._lock, pytest.raises(PortAudioError):
        Recorder().start()
    assert sd.rescans == 0


def test_rescan_skipped_after_a_stream_was_abandoned(sd, monkeypatch):
    monkeypatch.setattr(recorder, "_any_wedged", True)
    sd.stale = True
    with pytest.raises(PortAudioError):
        Recorder().start()
    assert recorder.refresh_devices() is False
    assert sd.rescans == 0


def test_rescan_refused_while_a_stream_is_open(sd):
    r = Recorder()
    r.start()
    assert recorder.refresh_devices() is False  # Pa_Terminate would kill it
    r.stop()
    assert recorder.refresh_devices() is True


def test_native_rate_fallback_is_remembered_until_rescan(sd):
    sd.reject_16k = {0}
    r = Recorder()
    r.start()
    r.stop()
    assert sd.opens == [(16000, None), (48000, None)]
    r.start()
    r.stop()
    assert sd.opens[2:] == [(48000, None)]  # straight to native
    assert recorder.refresh_devices() is True
    r.start()
    r.stop()
    assert sd.opens[3:] == [(16000, None), (48000, None)]  # cache cleared


def test_resampled_to_16k_on_read(sd):
    sd.reject_16k = {0}
    r = Recorder()
    r.start()
    assert len(r.snapshot()) == 3200  # 0.2 s captured at 48 kHz, read at 16 kHz
    r.stop()


def test_chosen_device_is_opened_by_name(sd):
    r = Recorder(device="USB Mic")
    r.start()
    r.stop()
    assert sd.opens == [(16000, 2)]


def test_missing_chosen_device_falls_back_to_default(sd, capsys):
    r = Recorder(device="AirPods")
    r.start()
    r.stop()
    assert sd.opens == [(16000, None)]
    assert "not connected" in capsys.readouterr().out


def test_output_only_devices_are_not_listed(sd):
    assert recorder.list_input_devices() == ["Built-in Mic", "USB Mic"]


# ---------- StartupFilter: the mic's wake-up gap and pop ----------


def run_filter(levels, rate=16000, block=160):
    f = recorder.StartupFilter(rate)
    return [f.accept(level, block) for level in levels]


def test_startup_gap_and_pop_are_dropped():
    """MacBook mic, 2026-12-04: ~0.4 s of zeros, an ~80 ms pop, then audio."""
    levels = [0.0] * 40 + [0.15] * 8 + [0.002] * 30  # 10 ms blocks
    kept = run_filter(levels)
    assert not any(kept[:48])  # gap and pop
    first_live = kept.index(True)
    assert 0.5 <= first_live / 100 <= 0.56  # live ~120 ms after the pop began
    assert all(kept[first_live:])


def test_device_without_a_gap_goes_live_after_the_probe():
    kept = run_filter([0.05] * 30)
    assert kept.index(True) == 10  # 0.1 s probe
    assert all(kept[10:])


def test_tail_of_the_previous_stream_does_not_hide_the_gap():
    levels = [0.003] * 3 + [0.0] * 30 + [0.15] * 8 + [0.002] * 20
    kept = run_filter(levels)
    assert not any(kept[:41])  # residue, gap, and pop all dropped


def test_muted_mic_stops_filtering_after_the_max_wait():
    kept = run_filter([0.0] * 200)
    assert kept.index(True) == 150  # 1.5 s
