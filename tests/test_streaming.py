"""StreamingTranscriber driven by a fake recorder and a stubbed whisper."""

from __future__ import annotations

import threading
import time

import numpy as np

from voicebar import streaming
from voicebar.streaming import StreamingTranscriber

HYPOTHESES = [
    "the quick",
    "the quick brown fox",
    "the quick brown fox jumps over",
    "the quick brown fox jumps over the lazy dog",
]


class GrowingRecorder:
    """snapshot() returns one more second of non-silent audio each call."""

    def __init__(self):
        self.calls = 0

    def snapshot(self):
        self.calls += 1
        return np.full(16000 * (self.calls + 1), 0.1, dtype=np.float32)


def run(monkeypatch, **kwargs):
    passes = iter(HYPOTHESES)
    done = threading.Event()

    def fake_transcribe(samples):
        try:
            return next(passes)
        except StopIteration:
            done.set()
            return HYPOTHESES[-1]

    monkeypatch.setattr(streaming.asr, "transcribe_samples", fake_transcribe)
    st = StreamingTranscriber(GrowingRecorder(), threading.Lock(), interval=0.01, **kwargs)
    st.start()
    assert done.wait(5)
    st.stop()
    return st


def test_live_typing_commits_agreed_words_and_reports_hypotheses(monkeypatch):
    typed, heard = [], []
    st = run(monkeypatch, on_delta=typed.append, on_hypothesis=heard.append)
    assert heard[: len(HYPOTHESES)] == HYPOTHESES
    assert "".join(typed) == " ".join(st.committed_words)
    assert st.committed_words[:4] == ["the", "quick", "brown", "fox"]
    assert not st.preview_only


def test_preview_only_reports_hypotheses_but_commits_nothing(monkeypatch):
    heard = []
    st = run(monkeypatch, on_delta=None, on_hypothesis=heard.append)
    assert heard[: len(HYPOTHESES)] == HYPOTHESES
    assert st.preview_only
    assert st.committed_words == []  # caller pastes the full final transcript


def test_a_failing_hypothesis_callback_does_not_stop_typing(monkeypatch):
    typed = []

    def boom(_text):
        raise RuntimeError("overlay gone")

    st = run(monkeypatch, on_delta=typed.append, on_hypothesis=boom)
    assert st.committed_words
    assert typed
