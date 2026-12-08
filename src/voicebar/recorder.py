from __future__ import annotations

import io
import threading

import numpy as np
import sounddevice as sd
import soundfile as sf

from . import devices

SAMPLE_RATE = 16000
CHANNELS = 1
# No hard recording cap by default: record until PTT is released. Set a float
# to re-arm an auto-stop timer (sets `clipped`). Each live streaming pass
# re-transcribes the whole buffer, so long clips trade snappier live typing
# for completeness — see streaming.py.
MAX_SECONDS: float | None = None

# Bound on how long stopping the input stream may block. PortAudio's
# Pa_StopStream can deadlock against the CoreAudio HAL IO thread (observed
# 2026-08-25: AudioOutputUnitStop held the AudioUnit mutex while waiting on
# the HAL IO mutex, whose owner was inside PortAudio's startStopCallback
# waiting on the AudioUnit mutex). The captured frames don't depend on the
# stream closing, so on timeout the stream is abandoned instead of hanging
# the caller forever.
STOP_TIMEOUT_SECONDS = 3.0

# Bound on how long opening the input stream may block. Pa_OpenStream takes
# the same CoreAudio HAL mutex that an abandoned close (above) can hold
# forever (observed 2026-09-02: a PTT press after an abandoned stop sat in
# Pa_OpenStream → HALB_Mutex::Lock and never returned). Opening on a helper
# thread with a bounded join turns that deadlock into a surfaced error.
OPEN_TIMEOUT_SECONDS = 5.0


# The MacBook microphone starts every stream with ~0.3–0.6 s of digital
# silence followed by a loud ~80 ms pop before real audio arrives (measured
# 2026-12-04: frame RMS 0.000 … 0.000, then 0.10–0.19, then room level). A
# brief tap of the PTT key recorded nothing but that, and whisper transcribed
# silence-plus-pop as "Thank you." or "Bye." — typed into whatever app was
# focused. StartupFilter drops that artifact from every stream.
STARTUP_SILENCE_LEVEL = 1e-4  # below any real mic's noise: the device isn't delivering yet
STARTUP_PROBE_SECONDS = 0.1  # sound all through this window: no startup gap, go live
STARTUP_MAX_WAIT_SECONDS = 1.5  # still silent after this: go live anyway (muted mic)
STARTUP_POP_SECONDS = 0.12  # dropped after the first sound that follows the gap


class StartupFilter:
    """Decides, block by block, whether a new stream is delivering real audio
    yet. accept() returns False for blocks that belong to the startup gap or
    the pop that ends it, True from then on.

    A device without the gap (sound from the first block) goes live after
    STARTUP_PROBE_SECONDS, so at most that much real audio is lost.
    """

    def __init__(self, samplerate: int) -> None:
        self._rate = samplerate
        self._elapsed = 0  # frames seen so far
        self._gap_seen = False
        self._sound_at: int | None = None  # frame index of the first sound after the gap
        self.live = False

    def accept(self, level: float, frames: int) -> bool:
        if self.live:
            return True
        start = self._elapsed
        self._elapsed += frames
        silent = level < STARTUP_SILENCE_LEVEL
        if self._sound_at is not None:
            # Inside the pop: live once it has had time to pass.
            if start - self._sound_at >= STARTUP_POP_SECONDS * self._rate:
                self.live = True
            return self.live
        if silent:
            self._gap_seen = True
            if self._elapsed >= STARTUP_MAX_WAIT_SECONDS * self._rate:
                self.live = True  # nothing is coming; stop filtering
            return False
        if self._gap_seen:
            self._sound_at = start  # first sound after the gap: the pop
            return False
        # Sound before any gap: either a device with no gap, or the tail of
        # the previous stream. Give it the probe window to show a gap.
        if self._elapsed >= STARTUP_PROBE_SECONDS * self._rate:
            self.live = True
        return False


class StreamOpenTimeout(RuntimeError):
    """Opening the mic stream hung — the CoreAudio HAL is likely wedged by an
    earlier abandoned stream close; only an app restart recovers."""


# Set once any Recorder in this process abandons a stream (or a PortAudio
# re-init hangs). Re-initializing PortAudio (refresh_devices) is unsafe then:
# Pa_Terminate would try to close the abandoned stream and block on the same
# HAL mutex it is stuck behind.
_any_wedged = False

# Serializes everything that opens a stream or re-initializes PortAudio, so a
# device re-scan can never run underneath an open in progress. Reentrant:
# Recorder.start() re-scans while already holding it.
_pa_lock = threading.RLock()

# Streams currently open through a Recorder. Pa_Terminate closes every stream
# in the process, so a re-scan is refused while this is non-zero.
_active_streams = 0
_count_lock = threading.Lock()

# CoreAudio's device list as of the last Pa_Initialize (which `import
# sounddevice` ran above). devices_changed() compares against it.
_scan_signature = devices.signature()

# PortAudio device indexes that rejected the 16 kHz open but work at their
# native rate: go straight to native next time instead of failing first on
# every press (saves the failed open and six `||PaMacCore` log lines).
# Indexes are only meaningful until the next re-scan, which clears this.
_native_only: set[int] = set()


def _stream_opened() -> None:
    global _active_streams
    with _count_lock:
        _active_streams += 1


def _stream_closed() -> None:
    global _active_streams
    with _count_lock:
        _active_streams = max(0, _active_streams - 1)


def devices_changed() -> bool:
    """True if CoreAudio's device list or default input differs from what
    PortAudio captured at its last initialization (its view is stale)."""
    global _scan_signature
    sig = devices.signature()
    if sig is None:
        return False
    if _scan_signature is None:
        _scan_signature = sig
        return False
    return sig != _scan_signature


def list_input_devices() -> list[str]:
    """Names of the input devices PortAudio currently knows about."""
    try:
        return [d["name"] for d in sd.query_devices() if d["max_input_channels"] > 0]
    except Exception:  # noqa: BLE001
        return []


def refresh_devices() -> bool | None:
    """Re-enumerate audio devices by restarting PortAudio.

    PortAudio snapshots the device list (and the default input) once, at
    Pa_Initialize, and never updates it. When a device comes or goes after
    launch (iPhone Continuity mic, AirPods, USB/conferencing mics, Teams/Zoom
    virtual devices re-registering), the cached CoreAudio device ID goes stale
    and every later open fails — at 16 kHz and the native rate alike — with
    CoreAudio -10851 / PaErrorCode -9986, until the app restarts (observed
    2026-12-03: 32 consecutive failed presses after 4 days of uptime while a
    fresh process opened the same mic fine).

    Returns True if refreshed, False if skipped (unsafe right now), None if
    the re-init itself hung (the HAL is wedged; caller should treat it like a
    StreamOpenTimeout). Pa_Terminate closes every open stream, so this skips
    while any Recorder stream is open, while an open is in progress on another
    thread, and while TTS playback holds the playback lock.
    """
    global _scan_signature, _any_wedged
    if _any_wedged:
        return False
    from . import playback

    if not _pa_lock.acquire(blocking=False):
        return False
    try:
        if _active_streams:
            return False
        if not playback._lock.acquire(blocking=False):
            return False
        try:
            # Read before the re-init: a change landing mid-way then still
            # differs from what we store and triggers another re-scan.
            sig = devices.signature()

            def _reinit() -> None:
                while sd._initialized:
                    sd._terminate()
                sd._initialize()

            t = threading.Thread(target=_reinit, daemon=True)
            t.start()
            t.join(OPEN_TIMEOUT_SECONDS)
            if t.is_alive():
                _any_wedged = True  # PortAudio is mid-(re)init forever
                return None
            if sig is not None:
                _scan_signature = sig
            _native_only.clear()
            return True
        finally:
            playback._lock.release()
    finally:
        _pa_lock.release()


class Recorder:
    def __init__(
        self,
        samplerate: int = SAMPLE_RATE,
        channels: int = CHANNELS,
        max_seconds: float | None = MAX_SECONDS,
        device: str | None = None,
    ) -> None:
        # `samplerate` is the *output* rate every consumer sees. The mic may be
        # opened at a different native rate (see start()); reads downsample to
        # this on the way out.
        self.samplerate = samplerate
        self.channels = channels
        self.max_seconds = max_seconds
        # Input device *name* (None = system default). Resolved to a PortAudio
        # index at every open, because indexes change across re-scans.
        self.device = device
        self._capture_rate = samplerate
        self._stream: sd.InputStream | None = None
        self._accept: dict[str, bool] | None = None
        self._frames: list[np.ndarray] = []
        self._lock = threading.Lock()
        self._timer: threading.Timer | None = None
        self.clipped = False
        self.error: str | None = None
        # RMS of the most recent audio block (0..1), for the overlay's
        # waveform. Written by the audio callback, read by the UI thread.
        self.level = 0.0
        # Set once a stream close or open hangs in CoreAudio. An abandoned
        # stream keeps the microphone physically open (macOS shows the mic
        # indicator) and can't be closed from this process — the app must
        # restart to release it. See app.py:_recover_wedged_mic.
        self.wedged = False

    def _open_stream(self, samplerate: int, device: int | None) -> sd.InputStream:
        # Per-stream accept flag: an abandoned stream (see stop_internal) may
        # keep firing its callback; the flag stops it from polluting frames
        # captured by a later stream.
        accept = {"accept": True}
        startup = StartupFilter(samplerate)

        def _callback(indata, frames, time_info, status) -> None:
            if status:
                self.error = str(status)
            if not accept["accept"]:
                return
            level = float(np.sqrt(np.mean(np.square(indata))))
            if not startup.accept(level, frames):
                return  # mic still waking up (see StartupFilter)
            self.level = level
            with self._lock:
                self._frames.append(indata.copy())

        result: dict[str, object] = {}

        def _open() -> None:
            try:
                stream = sd.InputStream(
                    samplerate=samplerate,
                    channels=self.channels,
                    dtype="float32",
                    callback=_callback,
                    device=device,
                )
                stream.start()
            except Exception as e:  # noqa: BLE001
                result["error"] = e
                return
            result["stream"] = stream
            if not accept["accept"]:
                # The join below already timed out and abandoned this open;
                # best-effort close so a late success doesn't leak a stream.
                try:
                    stream.stop()
                    stream.close()
                except Exception as e:  # noqa: BLE001
                    print(f"[recorder] late stream close failed: {e}", flush=True)

        opener = threading.Thread(target=_open, daemon=True)
        opener.start()
        opener.join(OPEN_TIMEOUT_SECONDS)
        if opener.is_alive():
            accept["accept"] = False  # a late open must not capture anything
            self._mark_wedged()
            raise StreamOpenTimeout(
                f"Opening the microphone hung for {OPEN_TIMEOUT_SECONDS:.0f}s "
                "(audio system wedged?) — quit and relaunch the app"
            )
        if "error" in result:
            raise result["error"]
        self._accept = accept
        _stream_opened()
        return result["stream"]

    def start(self) -> None:
        with self._lock:
            self._frames.clear()
        self.clipped = False
        self.error = None
        with _pa_lock:
            # PortAudio's device list goes stale when devices change after
            # launch (see refresh_devices). Catch that before opening...
            if devices_changed() and self._rescan():
                print(
                    "[recorder] audio devices changed; re-scanned before opening the mic",
                    flush=True,
                )
            try:
                self._open_any_rate()
            except StreamOpenTimeout:
                raise
            except Exception as e:
                # ...and if the open fails at both rates anyway, re-scan once
                # and retry before surfacing the error.
                if not self._rescan(cause=e):
                    raise
                print(
                    f"[recorder] mic open failed ({e}); re-scanned audio devices, retrying",
                    flush=True,
                )
                self._open_any_rate()
                print("[recorder] mic opened after device re-scan", flush=True)

        if self.max_seconds is not None:
            def _on_max() -> None:
                self.clipped = True
                self.stop_internal()

            self._timer = threading.Timer(self.max_seconds, _on_max)
            self._timer.daemon = True
            self._timer.start()

    def _rescan(self, cause: Exception | None = None) -> bool:
        """refresh_devices(), turning a hung re-init into StreamOpenTimeout."""
        refreshed = refresh_devices()
        if refreshed is None:
            self._mark_wedged()
            raise StreamOpenTimeout(
                "Re-scanning audio devices hung (audio system wedged?) "
                "— quit and relaunch the app"
            ) from cause
        return refreshed

    def _mark_wedged(self) -> None:
        global _any_wedged
        self.wedged = True
        _any_wedged = True

    def _resolve_device(self) -> int | None:
        """PortAudio index of the chosen input device; None = system default
        (also when the chosen device isn't connected right now)."""
        if not self.device:
            return None
        try:
            for i, d in enumerate(sd.query_devices()):
                if d["name"] == self.device and d["max_input_channels"] > 0:
                    return i
        except Exception:  # noqa: BLE001
            return None
        print(
            f"[recorder] input device {self.device!r} is not connected; "
            "using the system default",
            flush=True,
        )
        return None

    def _open_any_rate(self) -> None:
        # Many USB/conferencing mics (e.g. Anker PowerConf) reject opening at an
        # arbitrary rate like 16 kHz with CoreAudio error -10851 and capture
        # nothing. Fall back to the device's native rate and resample to our
        # target on read rather than asking the hardware to convert.
        device = self._resolve_device()
        native: int | None = None
        key: int | None = None
        try:
            info = (
                sd.query_devices(device)
                if device is not None
                else sd.query_devices(kind="input")
            )
            native = int(info["default_samplerate"])
            key = info.get("index")
        except Exception:  # noqa: BLE001
            native = key = None  # no fallback rate known; 16 kHz decides

        can_fall_back = native is not None and native != self.samplerate
        if can_fall_back and key is not None and key in _native_only:
            self._capture_rate = native
            self._stream = self._open_stream(native, device)
            return

        self._capture_rate = self.samplerate
        try:
            self._stream = self._open_stream(self.samplerate, device)
        except StreamOpenTimeout:
            raise  # the HAL is wedged; retrying at another rate would hang too
        except Exception as e:
            if not can_fall_back:
                raise
            print(
                f"[recorder] {self.samplerate} Hz rejected ({e}); "
                f"capturing at native {native} Hz and resampling",
                flush=True,
            )
            self._capture_rate = native
            self._stream = self._open_stream(native, device)
            if key is not None:
                _native_only.add(key)  # remembered until the next re-scan

    def stop_internal(self) -> None:
        """Close the input stream without ever blocking longer than
        STOP_TIMEOUT_SECONDS; the frames captured so far stay readable either
        way. See STOP_TIMEOUT_SECONDS for the CoreAudio deadlock this guards
        against."""
        stream, self._stream = self._stream, None
        accept, self._accept = self._accept, None
        self.level = 0.0
        if stream is None:
            return

        def _close() -> None:
            try:
                stream.stop()
                stream.close()
            except Exception:
                pass
            finally:
                if accept is not None:
                    accept["accept"] = False
                _stream_closed()

        closer = threading.Thread(target=_close, daemon=True)
        closer.start()
        closer.join(STOP_TIMEOUT_SECONDS)
        if closer.is_alive():
            if accept is not None:
                accept["accept"] = False  # drop anything the wedged stream still delivers
            self._mark_wedged()  # the mic stays open until the process exits
            print(
                "[recorder] stream stop hung (CoreAudio deadlock?); "
                "abandoning the stream and keeping captured audio",
                flush=True,
            )

    def _to_output(self, samples: np.ndarray) -> np.ndarray:
        """Mono float32 at the output samplerate, resampling if the mic was
        opened at a different native rate."""
        if samples.ndim > 1:
            samples = samples.squeeze(-1)
        if self._capture_rate != self.samplerate and len(samples):
            import scipy.signal as ss

            samples = ss.resample_poly(
                samples, self.samplerate, self._capture_rate
            ).astype(np.float32)
        return samples

    def stop(self) -> bytes:
        if self._timer is not None:
            self._timer.cancel()
            self._timer = None
        self.stop_internal()
        with self._lock:
            if not self._frames:
                return b""
            samples = np.concatenate(self._frames, axis=0)
        samples = self._to_output(samples)
        buf = io.BytesIO()
        sf.write(buf, samples, self.samplerate, format="WAV", subtype="PCM_16")
        return buf.getvalue()

    def snapshot(self) -> np.ndarray:
        """Mono float32 copy of everything captured so far, while recording."""
        with self._lock:
            if not self._frames:
                return np.zeros(0, dtype=np.float32)
            samples = np.concatenate(self._frames, axis=0)
        return self._to_output(samples)

    def drain_new(self) -> np.ndarray:
        """Pop and return frames captured since the last drain (mono float32).

        Unlike snapshot()/stop() this *removes* the returned frames, so a
        long-running consumer can transcribe and persist in chunks while
        memory stays flat. Do not mix with snapshot()/stop() on the same
        recorder — draining defeats their cumulative semantics. Returns an
        empty array when no new audio has arrived.
        """
        with self._lock:
            if not self._frames:
                return np.zeros(0, dtype=np.float32)
            frames, self._frames = self._frames, []
        samples = np.concatenate(frames, axis=0)
        return self._to_output(samples)

    @property
    def is_recording(self) -> bool:
        return self._stream is not None

    @property
    def has_audio(self) -> bool:
        """True if any frames were captured (also after the 30 s auto-stop)."""
        with self._lock:
            return bool(self._frames)
