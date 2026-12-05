from __future__ import annotations

import io
import time
from collections.abc import Callable

import numpy as np
import soundfile as sf

import mlx_whisper

DEFAULT_MODEL = "mlx-community/whisper-small-mlx-q4"
# Menu label -> Hugging Face repo, in menu order.
MODELS = {
    "Small (fastest, 200 MB)": DEFAULT_MODEL,
    "Large v3 Turbo, compact (470 MB)": "mlx-community/whisper-large-v3-turbo-q4",
    "Large v3 Turbo (1.6 GB)": "mlx-community/whisper-large-v3-turbo",
}
# Menu label -> whisper language code (None = detect per clip).
LANGUAGES = {
    "Auto-detect": None,
    "English": "en",
    "Spanish": "es",
    "Portuguese": "pt",
    "French": "fr",
    "German": "de",
    "Italian": "it",
    "Japanese": "ja",
    "Chinese": "zh",
    "Hindi": "hi",
    "Korean": "ko",
}
TARGET_SR = 16000

# Current settings. The app sets these from config at startup and from the
# menu; change MODEL_REPO only while holding the engine lock, then warmup().
MODEL_REPO = DEFAULT_MODEL
LANGUAGE: str | None = "en"
# Returns the vocabulary prompt for the next pass (vocabulary.current_prompt),
# or None. Called on every pass so file edits apply without a restart.
prompt_provider: Callable[[], str | None] | None = None


# time.monotonic() of the last whisper run. After a long idle the model's
# weights get paged out under memory pressure and the next pass is slow, so
# the app pre-warms on a PTT press when this is stale (app.py:_prewarm_asr).
last_run = time.monotonic()


def warmup() -> None:
    global last_run
    silence = np.zeros(TARGET_SR, dtype=np.float32)
    mlx_whisper.transcribe(silence, path_or_hf_repo=MODEL_REPO, fp16=True)
    last_run = time.monotonic()


def transcribe_wav_bytes(wav_bytes: bytes) -> str:
    samples, sr = sf.read(io.BytesIO(wav_bytes), dtype="float32", always_2d=False)
    return transcribe_samples(samples, sr)


def transcribe_samples(samples: np.ndarray, sr: int = TARGET_SR) -> str:
    if samples.ndim > 1:
        samples = samples.mean(axis=1)
    if sr != TARGET_SR:
        import scipy.signal as ss

        samples = ss.resample_poly(samples, TARGET_SR, sr).astype(np.float32)
    duration = len(samples) / TARGET_SR

    prompt = None
    if prompt_provider is not None:
        try:
            prompt = prompt_provider()
        except Exception as e:  # noqa: BLE001
            print(f"[asr] vocabulary unavailable: {e}", flush=True)

    t0 = time.time()
    result = mlx_whisper.transcribe(
        samples,
        path_or_hf_repo=MODEL_REPO,
        fp16=True,
        language=LANGUAGE,
        condition_on_previous_text=False,
        initial_prompt=prompt,
    )
    text = _clean_result(result)
    if text and len(text.split()) <= SHORT_OUTPUT_WORDS and not has_speech_dynamics(samples):
        # See has_speech_dynamics: a short phrase over steady sound is the
        # classic whisper hallucination, and its confidence scores look real.
        print("[asr] dropped a short phrase heard over steady noise or silence", flush=True)
        text = ""
    global last_run
    last_run = time.monotonic()
    elapsed = time.time() - t0
    rtf = duration / elapsed if elapsed else 0.0
    print(f"[asr] {duration:.1f}s audio in {elapsed:.2f}s (rtf={rtf:.1f}x)", flush=True)
    return text


# Whisper invents short phrases over silence and steady noise — the turbo
# models answer "Thank you." to a second of silence with full confidence
# (no_speech_prob 0.000, avg_logprob -0.3: indistinguishable from the spoken
# phrase by score; measured 2026-12-04), and the small model returns "you"
# for a hum. Speech is bursty: syllables stand well above the quietest parts
# of the clip. Steady sound is not. A short output with no such bursts is
# dropped. Only short outputs are checked, so a long dictation in a noisy
# room can never be discarded by this.
SHORT_OUTPUT_WORDS = 3
FRAME_SECONDS = 0.02
BURST_RATIO = 2.5  # a frame this many times louder than the floor is a burst
MIN_BURST_SECONDS = 0.08


def has_speech_dynamics(samples: np.ndarray) -> bool:
    """True if the clip has bursts of energy well above its own noise floor.

    Scale-invariant (works for soft speech and loud rooms alike): the floor
    is the 10th-percentile frame level of this clip, not a fixed threshold.
    """
    frame = int(FRAME_SECONDS * TARGET_SR)
    n = len(samples) // frame
    if n < 3:
        return False
    frames = samples[: n * frame].astype(np.float64).reshape(n, frame)
    levels = np.sqrt(np.mean(frames * frames, axis=1))
    floor = float(np.percentile(levels, 10))
    # 1e-5 is below any real microphone's noise; it keeps digital silence
    # (floor 0) from making every non-zero frame count as a burst.
    bursts = int(np.sum(levels > max(BURST_RATIO * floor, 1e-5)))
    return bursts * FRAME_SECONDS >= MIN_BURST_SECONDS


# Standard whisper hallucination heuristics: a repetition loop compresses
# extremely well (high compression_ratio); text invented over silence pairs
# high no_speech_prob with low avg_logprob.
COMPRESSION_RATIO_MAX = 2.4
NO_SPEECH_MAX = 0.6
LOGPROB_MIN = -1.0


def _clean_result(result: dict) -> str:
    segments = result.get("segments")
    if not segments:
        return (result.get("text") or "").strip()
    kept = []
    for seg in segments:
        if (seg.get("compression_ratio") or 0.0) > COMPRESSION_RATIO_MAX:
            continue
        if (
            (seg.get("no_speech_prob") or 0.0) > NO_SPEECH_MAX
            and (seg.get("avg_logprob") or 0.0) < LOGPROB_MIN
        ):
            continue
        kept.append(seg.get("text") or "")
    return "".join(kept).strip()
