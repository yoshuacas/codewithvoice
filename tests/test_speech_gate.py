"""has_speech_dynamics: steady sound is not speech; bursts are."""

import numpy as np

from voicebar.engine.asr import has_speech_dynamics

SR = 16000
rng = np.random.default_rng(0)


def noise(seconds: float, level: float) -> np.ndarray:
    return (rng.standard_normal(int(seconds * SR)) * level).astype(np.float32)


def burst_in_noise(floor: float, burst: float, burst_seconds: float = 0.3) -> np.ndarray:
    return np.concatenate([noise(0.3, floor), noise(burst_seconds, burst), noise(0.3, floor)])


def test_silence_and_steady_noise_have_no_speech():
    assert not has_speech_dynamics(np.zeros(SR, dtype=np.float32))
    for level in (0.002, 0.01, 0.03):
        assert not has_speech_dynamics(noise(3.0, level))
    hum = (0.01 * np.sin(2 * np.pi * 120 * np.arange(2 * SR) / SR)).astype(np.float32)
    assert not has_speech_dynamics(hum)


def test_a_burst_above_the_floor_is_speech():
    assert has_speech_dynamics(burst_in_noise(floor=0.005, burst=0.08))


def test_scale_does_not_matter():
    clip = burst_in_noise(floor=0.005, burst=0.08)
    assert has_speech_dynamics(clip * 0.01)  # soft speech, quiet mic
    assert has_speech_dynamics(clip * 5.0)


def test_loud_room_still_passes_when_speech_stands_out():
    assert has_speech_dynamics(burst_in_noise(floor=0.03, burst=0.1))


def test_a_blip_too_short_to_be_a_word_is_not_speech():
    assert not has_speech_dynamics(burst_in_noise(floor=0.005, burst=0.08, burst_seconds=0.03))
    assert not has_speech_dynamics(noise(0.04, 0.05))  # under three frames
