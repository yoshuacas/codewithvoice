from __future__ import annotations

import os
import subprocess
import threading
import time
from pathlib import Path

import rumps
from PyObjCTools import AppHelper

from . import (
    ai_edit,
    bundle,
    cleanup,
    clips,
    context,
    diagnostics,
    ducking,
    history,
    llm,
    login_item,
    logutil,
    permissions,
    pipeline,
    replacements,
    vocabulary,
)
from . import recorder as recorder_mod
from .engine import asr, tts
from .hotkeys import (
    PTT_KEYS,
    HotkeyManager,
    down_sources,
    ptt_key,
    ptt_key_reads,
    set_ptt_key,
)
from .inject import inject_text, type_text
from .interview import InterviewSession
from .overlay import Overlay
from .playback import play_async
from .recorder import Recorder
from .selection import _wait_modifiers_released as wait_modifiers_released
from .selection import grab_selection
from .settings_window import SettingsWindow
from .speech_clean import clean_for_speech
from .spool import SpoolWatcher
from .state import Runtime, load_config, save_config
from .streaming import StreamingTranscriber

DEFAULT_VOICE = "af_heart"
VOICES = [
    "af_heart",
    "af_bella",
    "af_nicole",
    "af_sarah",
    "am_michael",
    "am_adam",
    "bf_emma",
    "bm_george",
]

ICON_IDLE = "●"
# Idle while an AI feature is on but Claude can't be reached: dictation still
# works (rule-based cleanup), in a reduced way. A yellow dot, because menu-bar
# text is drawn monochrome and only an emoji can carry color.
ICON_AI_DOWN = "🟡"
ICON_REC = "🔴"
ICON_INTERVIEW = "🎙"
ICON_BUSY = "⏳"
ICON_OK = "✓"
ICON_WARN = "⚠"
ICON_EMPTY = "∅"

# PTT watchdog: how often to read the physical Right Option state while
# recording, and how many consecutive "up" reads end the recording (~0.3 s).
PTT_WATCHDOG_INTERVAL = 0.1
PTT_WATCHDOG_UP_POLLS = 3

# Pre-warm whisper on a press when it hasn't run for this long: under memory
# pressure its weights get paged out, and paging them back in while the user
# is still speaking beats doing it after release (observed 2026-11-28: 3.9 s
# to transcribe 0.5 s of audio after a long idle).
PREWARM_IDLE_SECONDS = 120.0

# How often to compare CoreAudio's device list with PortAudio's snapshot.
DEVICE_POLL_SECONDS = 3.0

# Health check: PTT states that outlive every bound in the code are stuck.
# Opening the mic is bounded at ~15 s (open + re-scan + retry); finishing is
# stop (3 s) + ASR + typing, generous here for a long clip under swap.
HEALTH_INTERVAL = 5.0
STUCK_STARTING_SECONDS = 30.0
STUCK_FINISHING_SECONDS = 180.0
# With no readable key state the watchdog can't arm, so a missed key-up would
# record forever; a hands-free recording has no key to watch at all. Cap
# those cases; what was captured is still transcribed.
UNWATCHED_RECORDING_MAX_SECONDS = 600.0

MIC_DEFAULT_LABEL = "System default"

# Text cleanup, in order. Runs on the paste path only (Live typing off):
# words typed live are final and never rewritten. Snippets go last so an
# expansion (a URL, a signature) is never touched by the other rules.
CLEANUP_STAGES = [
    pipeline.Stage(
        "dictionary",
        lambda t: replacements.apply(t, replacements.load(replacements.DICTIONARY_PATH)),
    ),
    pipeline.Stage("fillers", cleanup.remove_fillers, "remove_fillers"),
    pipeline.Stage("punctuation", cleanup.spoken_punctuation, "spoken_punctuation"),
    pipeline.Stage("lists", cleanup.format_lists, "format_lists"),
    pipeline.Stage(
        "snippets",
        lambda t: replacements.expand_snippets(t, replacements.load(replacements.SNIPPETS_PATH)),
    ),
]


def vocabulary_prompt() -> str | None:
    """Whisper prompt: the vocabulary file plus the dictionary's corrected
    spellings (if "super base -> Supabase" is a rule, hint "Supabase")."""
    terms = vocabulary.load_terms() + replacements.targets(replacements.DICTIONARY_PATH)
    return vocabulary.build_prompt(list(dict.fromkeys(terms)))

# A recording with less audio than this (after the mic's startup gap is
# stripped) was a tap of the key, not speech: it is discarded without running
# whisper, which would otherwise invent a phrase for it.
MIN_DICTATION_SECONDS = 0.3

# System sounds (in /System/Library/Sounds) for the optional start/stop cue.
SOUND_START = "Tink"
SOUND_STOP = "Pop"


def stuck_action(state: str, age: float, key_source: str | None) -> str | None:
    """What the health check should do about a PTT state held for `age`
    seconds: "restart-starting", "restart-finishing", "stop-recording", or
    None when the state is healthy."""
    if state == "starting" and age > STUCK_STARTING_SECONDS:
        return "restart-starting"
    if state == "finishing" and age > STUCK_FINISHING_SECONDS:
        return "restart-finishing"
    if (
        state == "recording"
        and key_source is None
        and age > UNWATCHED_RECORDING_MAX_SECONDS
    ):
        return "stop-recording"
    return None


_BOOL_SETTINGS = frozenset(
    {
        "live_typing", "mute_summaries", "overlay", "overlay_hidden_from_capture",
        "sounds", "remove_fillers", "spoken_punctuation", "format_lists",
        "save_clips", "ai_edit", "command_mode", "history", "hands_free", "duck_audio",
    }
)


def validate_setting(key: str, value) -> str | None:
    """Error message if `value` is not acceptable for config key `key`."""
    if key in _BOOL_SETTINGS:
        return None if isinstance(value, bool) else f"{key} must be true or false."
    if key == "voice":
        return None if value in VOICES else "Unknown voice."
    if key == "ptt_key":
        return None if value in PTT_KEYS else "Unknown dictation key."
    if key == "asr_model":
        return None if value in asr.MODELS.values() else "Unknown speech model."
    if key == "language":
        codes = {v or "auto" for v in asr.LANGUAGES.values()}
        return None if value in codes else "Unknown language."
    if key in ("input_device", "ai_aws_profile"):
        ok = value is None or (isinstance(value, str) and value.strip() == value and value)
        return None if ok else f"{key} must be a name or empty."
    if key in ("ai_aws_region", "ai_model"):
        ok = isinstance(value, str) and value and " " not in value
        return None if ok else f"{key} must be a non-empty value without spaces."
    if key == "history_days":
        ok = isinstance(value, int) and not isinstance(value, bool) and 1 <= value <= 3650
        return None if ok else "History days must be a whole number from 1 to 3650."
    if key == "styles":
        allowed = {*ai_edit.STYLES, ai_edit.STYLE_OFF}
        ok = isinstance(value, dict) and all(
            isinstance(k, str) and k and v in allowed for k, v in value.items()
        )
        return None if ok else "Styles must map an app bundle id to a known style."
    return f"Unknown setting: {key}"


def _wav_seconds(wav: bytes) -> float:
    """Duration of the 16-bit mono WAV that Recorder.stop() returns."""
    if not wav:
        return 0.0
    return max(0, len(wav) - 44) / 2 / recorder_mod.SAMPLE_RATE


def _models_cached() -> bool:
    """Best-effort check whether the speech models are already downloaded."""
    hub = Path.home() / ".cache" / "huggingface" / "hub"
    return all(
        (hub / f"models--{repo.replace('/', '--')}").exists()
        for repo in (asr.MODEL_REPO, tts.MODEL_REPO)
    )


def _ellipsize(text: str, limit: int = 100) -> str:
    return text if len(text) <= limit else text[: limit - 1] + "…"


def _notify(title: str, message: str) -> None:
    """Notification that degrades to a log line.

    rumps.notification raises when the interpreter lacks an Info.plist with
    CFBundleIdentifier (bare venv python). A failed notification must never
    take down the calling flow.
    """
    try:
        rumps.notification("CodeWithVoice", title, message)
    except Exception as e:  # noqa: BLE001
        print(f"[notify] {title}: {message} ({e})", flush=True)


class VoiceBarApp(rumps.App):
    def __init__(self) -> None:
        super().__init__("CodeWithVoice", title=ICON_BUSY, quit_button=None)
        self.config = load_config()
        asr.MODEL_REPO = str(self.config.get("asr_model") or asr.DEFAULT_MODEL)
        language = self.config.get("language", "en")
        asr.LANGUAGE = None if language in (None, "auto") else str(language)
        asr.prompt_provider = vocabulary_prompt
        self.recorder = Recorder(device=self.config.get("input_device"))
        self.overlay = Overlay(
            hidden_from_capture=self.config.get("overlay_hidden_from_capture", True),
            enabled=self.config.get("overlay", True),
        )
        self._engine_lock = threading.Lock()
        self._streamer: StreamingTranscriber | None = None
        # PTT state machine: idle → starting → recording → finishing → idle.
        # The hotkey callbacks only flip these under _ptt_lock and spawn
        # threads; the lock is never held across blocking work.
        self._ptt_state = "idle"
        self._ptt_state_since = time.monotonic()
        self._ptt_release_pending = False
        self._ptt_cancel_pending = False
        # Command Mode: Right Shift was pressed during this hold, so the
        # recording is an instruction for the selected text. _typed_any is
        # whether live typing has put words in the app during this hold.
        self._ptt_command = False
        self._typed_any = False
        # Hands-free: the recording continues with the key up until the next
        # tap (hotkeys double-tap). No key is held, so the watchdog stands
        # down and the health check's time cap applies.
        self._ptt_latched = False
        # A press that arrived while the previous recording was still being
        # finished or discarded (the second tap of a double-tap usually
        # does); it starts as soon as the state machine is idle again.
        self._ptt_press_pending = False
        self._ducker = ducking.Ducker()
        self._ptt_lock = threading.Lock()
        # Each press gets a generation number so a watchdog from an earlier
        # press can't stop a later one. _ptt_key_source is the key-state
        # source (hotkeys.KEY_SOURCES) that agreed the key was down once the
        # mic opened; only that source is trusted to end the recording. None
        # means no source could see the key, so the watchdog stays off.
        self._ptt_gen = 0
        self._ptt_key_source: str | None = None
        # Live typing in progress / number of typing bursts so far. Our own
        # synthesized keystrokes can make a key-state source read "up" while
        # the key is held, so the watchdog ignores polls during a burst and
        # re-checks its sources after each one.
        self._typing_active = False
        self._typing_seq = 0
        # Sources caught changing after our own typing; not armed again
        # until relaunch.
        self._unreliable_key_sources: set[str] = set()
        self._restarting = False
        # True while the sticky ⚠ on screen is a mic-open failure, so a later
        # successful device re-scan can clear it without waiting for a press.
        self._mic_error = False
        # Why Claude couldn't be reached on the last attempt, or None when AI
        # is working or off. While set, the idle icon is ICON_AI_DOWN.
        self._ai_error: str | None = None
        self._ai_fell_back = False  # the dictation in progress used the fallback
        self._started_at = time.time()
        self._interview: InterviewSession | None = None
        self._engines_ready = False
        self._load_seconds = 0.0
        set_ptt_key(str(self.config.get("ptt_key") or "alt_r"))
        self._hotkeys = HotkeyManager(
            on_ptt_down=self._on_ptt_down,
            on_ptt_up=self._on_ptt_up,
            on_speak=self._on_speak,
            on_ptt_cancel=self._on_ptt_cancel,
            on_ptt_command=self._on_ptt_command,
            on_ptt_latch=self._on_ptt_latch,
            on_paste_last=self._on_paste_last,
        )
        self._hotkeys.hands_free = bool(self.config.get("hands_free", True))
        self._spool = SpoolWatcher(on_text=self._on_spool_text)
        self._settings = SettingsWindow(self)
        self._build_menu()
        self._hotkeys.start()
        threading.Thread(target=self._load_engines, daemon=True).start()
        threading.Thread(target=self._device_watch_loop, daemon=True).start()
        threading.Thread(target=self._health_loop, daemon=True).start()

    # ---------- engine load ----------

    def _load_engines(self) -> None:
        t0 = time.time()
        if not _models_cached():
            _notify(
                "First run",
                "Downloading speech models (this can take a few minutes). "
                "The menu bar shows ⏳ until ready.",
            )
            AppHelper.callAfter(
                setattr,
                self.status_item,
                "title",
                "Status: downloading models (first run)…",
            )
        try:
            asr.warmup()
            tts.warmup(self.config.get("voice", DEFAULT_VOICE))
        except Exception as e:  # noqa: BLE001
            print(f"[load] failed: {e}", flush=True)
            AppHelper.callAfter(self._on_load_failed, str(e))
            return
        self._load_seconds = time.time() - t0
        print(f"[load] ready in {self._load_seconds:.1f}s", flush=True)
        AppHelper.callAfter(self._on_load_ready)

    def _on_load_ready(self) -> None:
        self._engines_ready = True
        self.title = self._idle_icon()
        self.status_item.title = f"Status: ready ({self._load_seconds:.0f}s load)"
        self._spool.start()  # only accept speak requests once Kokoro is up
        # First run, or a permission was revoked: show what is missing and
        # where to grant it, instead of hotkeys that silently do nothing.
        missing = [k for k, v in permissions.status().items() if v != "granted"]
        if missing:
            print(f"[permissions] not granted: {', '.join(missing)}", flush=True)
            self._settings.show("permissions")

    def _on_load_failed(self, msg: str) -> None:
        self.title = ICON_WARN
        self.status_item.title = f"Status: load failed — {_ellipsize(msg)}"
        _notify("Engines failed to load", msg)

    # ---------- menu ----------

    def _build_menu(self) -> None:
        """The menu holds status and the few things worth one click; every
        other setting lives in the settings window (settings_window.py)."""
        self.status_item = rumps.MenuItem("Status: loading models…")
        self.mic_menu = rumps.MenuItem("Microphone")
        self.live_typing_item = rumps.MenuItem("Live typing", callback=self._on_menu_toggle)
        self.mute_summaries_item = rumps.MenuItem(
            "Mute summaries", callback=self._on_menu_toggle
        )
        self.interview_item = rumps.MenuItem(
            "Start interview recording", callback=self._on_interview_toggle
        )
        self.menu = [
            self.status_item,
            self.interview_item,
            self.mic_menu,
            self.live_typing_item,
            self.mute_summaries_item,
            None,
            rumps.MenuItem("Settings…", callback=self._on_open_settings),
            rumps.MenuItem("History…", callback=self._on_open_history),
            rumps.MenuItem("Copy diagnostics", callback=self._on_copy_diagnostics),
            rumps.MenuItem("Quit", callback=self._on_quit),
        ]
        self._sync_menu()

    def _sync_menu(self) -> None:
        """Make the menu show the current config. Main thread only."""
        self.live_typing_item.state = 1 if self.config.get("live_typing", True) else 0
        self.mute_summaries_item.state = 1 if self.config.get("mute_summaries", False) else 0
        self._rebuild_mic_menu()

    def _rebuild_mic_menu(self) -> None:
        """(Re)fill the Microphone submenu from PortAudio's current device
        list. Main thread only."""
        chosen = self.config.get("input_device")
        if len(self.mic_menu):
            self.mic_menu.clear()
        default = rumps.MenuItem(MIC_DEFAULT_LABEL, callback=self._on_mic_pick)
        default.state = 0 if chosen else 1
        self.mic_menu.add(default)
        names = list(dict.fromkeys(recorder_mod.list_input_devices()))
        for name in names:
            if name == MIC_DEFAULT_LABEL:
                continue
            item = rumps.MenuItem(name, callback=self._on_mic_pick)
            item.state = 1 if name == chosen else 0
            self.mic_menu.add(item)
        if chosen and chosen not in names:
            # Keep the choice visible while its device is unplugged; recording
            # falls back to the system default until it returns.
            missing = rumps.MenuItem(f"{chosen} (not connected)")
            missing.state = 1
            self.mic_menu.add(missing)

    def _on_mic_pick(self, sender: rumps.MenuItem) -> None:
        title = str(sender.title)
        self.apply_setting("input_device", None if title == MIC_DEFAULT_LABEL else title)

    def _on_menu_toggle(self, sender: rumps.MenuItem) -> None:
        key = "live_typing" if sender is self.live_typing_item else "mute_summaries"
        self.apply_setting(key, not sender.state)

    def _on_open_settings(self, _sender) -> None:
        self._settings.show("general")

    def _on_open_history(self, _sender) -> None:
        self._settings.show("history")

    def _on_copy_diagnostics(self, _sender) -> None:
        with self._ptt_lock:
            ptt = f"{self._ptt_state} for {time.monotonic() - self._ptt_state_since:.0f}s"
            key_source = self._ptt_key_source
            unreliable = sorted(self._unreliable_key_sources)
        state = {
            "bundled": bundle.is_bundled(),
            "uptime": f"{(time.time() - self._started_at) / 3600:.1f} h",
            "engines ready": self._engines_ready,
            "menu title": self.title,
            "status line": self.status_item.title,
            "ptt state": ptt,
            "last key sources": key_source,
            "key sources dropped after typing": unreliable,
            "interview active": self._interview is not None,
            "config": self.config,
        }
        try:
            diagnostics.copy_to_clipboard(diagnostics.build_report(state))
        except Exception as e:  # noqa: BLE001
            self._warn("Diagnostics failed", str(e))
            return
        _notify("Diagnostics copied", "Paste the report wherever you need it.")

    # ---------- settings ----------

    def apply_setting(self, key: str, value) -> str | None:
        """Validate and apply one setting, with its side effects, and save.
        Returns an error message, or None on success. Main thread only.

        The single entry point for the menu and the settings window, so a
        setting behaves the same wherever it is changed.
        """
        if key == "start_at_login":
            if not bundle.is_bundled():
                return "Start at login is available in the installed app only."
            return login_item.set_enabled(bool(value))
        error = validate_setting(key, value)
        if error is not None:
            return error
        if key == "asr_model":
            return self._start_model_switch(value)  # saved once the model loads
        self.config[key] = value
        save_config(self.config)

        if key == "input_device":
            self.recorder.device = value  # read at the next mic open
            print(f"[devices] input device set to {value or 'system default'}", flush=True)
        elif key == "language":
            asr.LANGUAGE = None if value == "auto" else value  # read at the next pass
        elif key == "ptt_key":
            set_ptt_key(value)
            self._hotkeys.reset_ptt()
            # What was learned about key-state sources was for the old key.
            self._unreliable_key_sources.clear()
            print(f"[hotkeys] dictation key set to {ptt_key().label}", flush=True)
        elif key == "hands_free":
            self._hotkeys.hands_free = value
        elif key == "duck_audio" and not value:
            self._ducker.restore()
        elif key == "overlay":
            self.overlay.set_enabled(value)
        elif key in ("ai_edit", "command_mode"):
            if value:
                # Surfaces credential problems now rather than at the first edit.
                llm.warm_async(on_result=self._set_ai_error, **self._llm_options())
            elif not (self.config.get("ai_edit") or self.config.get("command_mode")):
                self._set_ai_error(None)  # AI is off: nothing to be unavailable
        elif key == "save_clips" and value:
            _notify("Saving clips", f"Audio and text of each dictation go to {clips.CLIPS_DIR}")
        self._sync_menu()
        return None

    def settings_state(self) -> dict:
        """Everything the settings window shows. Main thread only."""
        return {
            "version": diagnostics._version(),
            "bundled": bundle.is_bundled(),
            "config": {**self.config, "styles": dict(self.config.get("styles") or {})},
            "start_at_login": login_item.is_enabled() if bundle.is_bundled() else None,
            "status": str(self.status_item.title),
            "ai_error": self._ai_error,
            "engines_ready": self._engines_ready,
            "options": {
                "voices": VOICES,
                "models": [{"label": k, "value": v} for k, v in asr.MODELS.items()],
                "languages": [
                    {"label": k, "value": v or "auto"} for k, v in asr.LANGUAGES.items()
                ],
                "styles": [*ai_edit.STYLES, ai_edit.STYLE_OFF],
                "mics": list(dict.fromkeys(recorder_mod.list_input_devices())),
                "ptt_keys": [{"label": k.label, "value": k.name} for k in PTT_KEYS.values()],
            },
            "default_styles": ai_edit.DEFAULT_APP_STYLES,
            "paths": {
                "clips": str(clips.CLIPS_DIR),
                "log": str(diagnostics.LOG_PATH),
                "history": str(history.DB_PATH),
            },
        }

    def _start_model_switch(self, repo: str) -> str | None:
        if repo == asr.MODEL_REPO:
            return None
        label = next(k for k, v in asr.MODELS.items() if v == repo)
        with self._ptt_lock:
            busy = self._ptt_state != "idle"
        if not self._engines_ready or busy or self._interview is not None:
            return "Busy. Wait for the current task to finish, then switch models."
        # Presses during the switch get the "still loading" notice.
        self._engines_ready = False
        self.title = ICON_BUSY
        self.status_item.title = f"Status: loading {label} (downloads on first use)…"
        threading.Thread(target=self._switch_model, args=(label, repo), daemon=True).start()
        return None

    def _switch_model(self, label: str, repo: str) -> None:
        previous = asr.MODEL_REPO
        t0 = time.time()
        error = None
        with self._engine_lock:
            asr.MODEL_REPO = repo
            try:
                asr.warmup()
            except Exception as e:  # noqa: BLE001
                error = str(e)
                asr.MODEL_REPO = previous
                try:
                    asr.warmup()  # reload the model we had
                except Exception as e2:  # noqa: BLE001
                    print(f"[load] could not restore {previous}: {e2}", flush=True)
        if error is None:
            print(f"[load] switched to {repo} in {time.time() - t0:.1f}s", flush=True)
            self.config["asr_model"] = repo
            save_config(self.config)
        AppHelper.callAfter(self._on_model_switched, label, error)

    def _on_model_switched(self, label: str, error: str | None) -> None:
        self._engines_ready = True
        self.title = self._idle_icon()
        self._set_status_ready()
        if error is not None:
            self._warn("Model switch failed", f"{label}: {error}")
        else:
            _notify("Speech model ready", label)

    def _llm_options(self) -> dict:
        return {
            "profile": self.config.get("ai_aws_profile") or None,
            "region": self.config.get("ai_aws_region") or llm.DEFAULT_REGION,
            "model": self.config.get("ai_model") or llm.DEFAULT_MODEL,
        }

    def _play_cue(self, name: str) -> None:
        if not self.config.get("sounds", False):
            return

        def _play() -> None:
            from AppKit import NSSound

            sound = NSSound.soundNamed_(name)
            if sound is not None:
                sound.play()

        AppHelper.callAfter(_play)

    def _on_interview_toggle(self, sender: rumps.MenuItem) -> None:
        if self._interview is not None:
            self._stop_interview()
            return
        if not self._engines_ready:
            self._not_ready_notice()
            return
        with self._ptt_lock:
            ptt_busy = self._ptt_state != "idle"
        if ptt_busy or self.recorder.is_recording:
            _notify("Busy", "Finish the current dictation before recording an interview.")
            return
        session = InterviewSession(
            self._engine_lock,
            on_progress=self._on_interview_progress,
            device=self.config.get("input_device"),
        )
        try:
            path = session.start()
        except Exception as e:  # noqa: BLE001
            self._warn(
                "Microphone error",
                f"{e}. Check the input device (System Settings → Sound) "
                "and Microphone permission.",
                sticky=True,
            )
            self._mic_error = True
            return
        self._mic_error = False
        self._interview = session
        sender.title = "Stop interview recording"
        self._set_title(ICON_INTERVIEW)
        self.status_item.title = "Interview: recording…"
        _notify("Interview recording", f"Saving to {path.name}")

    def _stop_interview(self) -> None:
        session, self._interview = self._interview, None
        self.interview_item.title = "Start interview recording"
        if session is None:
            return
        self._set_title(ICON_BUSY)
        self.status_item.title = "Interview: finishing transcription…"

        def _finish() -> None:
            try:
                path = session.stop()
            except Exception as e:  # noqa: BLE001
                self._warn("Interview save failed", str(e))
                if session.mic_wedged:
                    self._recover_wedged_mic()
                return
            AppHelper.callAfter(self._on_interview_saved, path)
            if session.mic_wedged:
                self._recover_wedged_mic()

        threading.Thread(target=_finish, daemon=True).start()

    def _on_interview_progress(self, status: str) -> None:
        # Runs on the session worker thread; touch the menu on the main thread.
        AppHelper.callAfter(setattr, self.status_item, "title", f"Interview: {status}")

    def _on_interview_saved(self, path) -> None:
        self.status_item.title = f"Status: ready ({self._load_seconds:.0f}s load)"
        self._flash_title(ICON_OK)
        if path is not None:
            _notify("Interview saved", str(path))

    def _on_quit(self, _sender) -> None:
        if self._interview is not None:
            try:
                self._interview.stop()  # flush + close the .wav/.txt cleanly
            except Exception as e:  # noqa: BLE001
                print(f"[quit] interview stop failed: {e}", flush=True)
            self._interview = None
        self._hotkeys.stop()
        self._spool.stop()
        self._ducker.restore(wait=1.5)  # never quit with the volume turned down
        rumps.quit_application()

    # ---------- main-thread title helpers ----------

    def _idle_icon(self) -> str:
        return ICON_AI_DOWN if self._ai_error else ICON_IDLE

    def _set_title(self, title: str) -> None:
        if title == ICON_IDLE:
            title = self._idle_icon()
        AppHelper.callAfter(setattr, self, "title", title)

    def _set_ai_error(self, error: str | None) -> None:
        """Record that Claude is unreachable (or reachable again) and update
        the idle icon and status line to match. Any thread."""
        changed = error != self._ai_error
        self._ai_error = error
        if not changed:
            return
        if error:
            print(f"[ai] unavailable: {error}", flush=True)
        else:
            print("[ai] available again", flush=True)
        with self._ptt_lock:
            idle = self._ptt_state == "idle"
        if idle and self._engines_ready and self._interview is None:
            self._set_title(ICON_IDLE)  # becomes the yellow dot when down
        self._set_status_ready()

    def _flash_title(self, transient: str, after: float = 0.6) -> None:
        self._set_title(transient)
        threading.Timer(after, self._set_title, args=(ICON_IDLE,)).start()

    def _set_status(self, text: str) -> None:
        AppHelper.callAfter(setattr, self.status_item, "title", text)

    def _set_status_ready(self) -> None:
        if self._interview is not None:
            return  # interview progress owns the status line
        if self._ai_error:
            self._set_status(
                f"Status: AI unavailable, using basic cleanup — {_ellipsize(self._ai_error)}"
            )
            return
        self._set_status(f"Status: ready ({self._load_seconds:.0f}s load)")

    def _warn(self, title: str, message: str, sticky: bool = False) -> None:
        """Surface an error: notification + ⚠ + reason in the Status item.

        Sticky warnings (e.g. mic open failures) keep ⚠ up until a later flow
        succeeds; the Status reason persists either way so the cause is
        visible from the menu even if the notification was missed.
        """
        # Log every warning: the ⚠ and notification are transient, and without
        # a log line there's no way to tell afterwards which failure fired.
        print(f"[warn] {title}: {message}", flush=True)
        self.overlay.show_error(title)
        _notify(title, message)
        self._set_status(f"Status: {title} — {_ellipsize(message)}")
        if sticky:
            self._set_title(ICON_WARN)
        else:
            self._flash_title(ICON_WARN, after=0.8)

    def _not_ready_notice(self) -> None:
        _notify(
            "Still loading", "Models aren't ready yet — try again in a moment."
        )

    # ---------- PTT flow ----------

    def _set_ptt_state(self, state: str) -> None:
        """Caller holds _ptt_lock. Timestamps the change for the health check."""
        self._ptt_state = state
        self._ptt_state_since = time.monotonic()

    def _on_ptt_down(self, from_pending: bool = False) -> None:
        # Runs on pynput's event-tap thread: flip state and spawn a thread,
        # nothing else. Opening the mic can block — Pa_OpenStream takes the
        # CoreAudio HAL mutex, which an abandoned stream close may hold
        # (observed 2026-09-02) — and a blocked tap callback freezes every
        # hotkey until it returns.
        if not self._engines_ready:
            self._not_ready_notice()
            return
        if self._interview is not None:
            return  # interview owns the mic; ignore PTT until it stops
        with self._ptt_lock:
            if not from_pending:
                self._ptt_latched = False  # a latch belongs to the press it follows
            if self._ptt_state != "idle":
                # Still finishing the previous recording: start when it's done.
                self._ptt_press_pending = True
                return
            self._set_ptt_state("starting")
            self._ptt_release_pending = False
            self._ptt_cancel_pending = False
            self._ptt_command = False
            self._typed_any = False
            self._ptt_gen += 1
        threading.Thread(target=self._begin_ptt, daemon=True).start()

    def _begin_ptt(self) -> None:
        self._play_cue(SOUND_START)  # before the mic opens, so it isn't recorded
        try:
            self.recorder.start()
        except Exception as e:  # noqa: BLE001
            with self._ptt_lock:
                self._ptt_press_pending = False  # don't retry into the same error
                self._set_ptt_state("idle")
            self._hotkeys.reset_ptt()
            if self.recorder.wedged:
                self._recover_wedged_mic()
                return
            self._mic_error = True
            self._warn(
                "Microphone error",
                f"{e}. Check the input device (System Settings → Sound) "
                "and Microphone permission.",
                sticky=True,
            )
            return
        self._mic_error = False
        self._set_status_ready()  # mic works again: clear any stale warn reason
        if self.config.get("ai_edit", False) or self.config.get("command_mode", False):
            llm.warm_async(on_result=self._set_ai_error, **self._llm_options())
        idle = time.monotonic() - asr.last_run
        if idle > PREWARM_IDLE_SECONDS:
            threading.Thread(target=self._prewarm_asr, args=(idle,), daemon=True).start()
        # Which key-state source can see Right Option held right now? Read
        # here, not in the tap callback: the mic open gave the state time to
        # settle, and a quick tap is handled by _ptt_release_pending below.
        reads = ptt_key_reads()
        sources = down_sources(reads, exclude=self._unreliable_key_sources)
        if self.config.get("duck_audio", False):
            self._ducker.duck()
        streamer = None
        live = self.config.get("live_typing", True)
        if live or self.overlay.enabled:
            # With live typing off the streamer still runs, preview-only, so
            # the Flow Bar can show the words being heard.
            streamer = StreamingTranscriber(
                self.recorder,
                self._engine_lock,
                on_delta=self._on_stream_delta if live else None,
                on_hypothesis=self._on_stream_hypothesis,
            )
        with self._ptt_lock:
            cancelled = self._ptt_cancel_pending
            if cancelled:
                # Cancelled while the mic was opening (Option used as a
                # modifier, or Esc): discard on this thread.
                self._ptt_cancel_pending = False
                self._ptt_release_pending = False
                self._set_ptt_state("finishing")
        if cancelled:
            self._discard_ptt(streamer=None, message=None)
            return
        with self._ptt_lock:
            if self._ptt_release_pending:
                # Key already released while the mic was opening (quick tap):
                # skip straight to the finish path on this thread.
                self._ptt_release_pending = False
                self._set_ptt_state("finishing")
                finish_now = True
            else:
                self._set_ptt_state("recording")
                if self._ptt_latched:
                    sources = []  # hands-free: no key is held, nothing to watch
                self._ptt_key_source = ",".join(sources) or None
                latched = self._ptt_latched
                self._streamer = streamer
                if streamer is not None:
                    streamer.start()  # just spawns a thread; safe under the lock
                finish_now = False
                gen = self._ptt_gen
        if not finish_now:
            if sources:
                threading.Thread(
                    target=self._ptt_watchdog, args=(gen, sources), daemon=True
                ).start()
            elif not latched:
                print(
                    "[ptt] key state unreadable; recording relies on the "
                    f"key-up event alone (reads: {reads})",
                    flush=True,
                )
        if finish_now:
            self._set_title(ICON_BUSY)
            self.overlay.show_busy()
            self._finish_ptt(None)
            return
        self._set_title(ICON_REC)
        self.overlay.show_listening(lambda: self.recorder.level)
        if latched:
            self.overlay.set_preview(f"Hands-free: tap {ptt_key().label} to stop")

    def _prewarm_asr(self, idle: float) -> None:
        t0 = time.time()
        try:
            with self._engine_lock:
                asr.warmup()
        except Exception as e:  # noqa: BLE001
            print(f"[asr] pre-warm failed: {e}", flush=True)
            return
        print(
            f"[asr] pre-warmed in {time.time() - t0:.2f}s after {idle:.0f}s idle",
            flush=True,
        )

    def _ptt_watchdog(self, gen: int, sources: list[str]) -> None:
        """Never keep the mic open while Right Option isn't physically held.

        The event tap can miss a key-up (tap disabled by a slow callback,
        secure input, a focus switch mid-press). Without this, the recording
        would run, mic open, until the next press. Polls the key state through
        `sources` (the ones that saw the key down at press time) and runs the
        normal release path once every one of them has read as up for
        PTT_WATCHDOG_UP_POLLS consecutive polls.

        Our own live typing must never look like a release: polls during a
        typing burst are ignored, and after each burst any source that no
        longer reads "down" is dropped as unreliable (see hotkeys.KEY_SOURCES).
        With no source left the watchdog stands down for this recording and
        the health check's time cap takes over.
        """
        print(f"[ptt] watchdog armed via {','.join(sources)}", flush=True)
        up_polls = 0
        seen_seq = self._typing_seq
        while True:
            time.sleep(PTT_WATCHDOG_INTERVAL)
            with self._ptt_lock:
                if self._ptt_gen != gen or self._ptt_state != "recording":
                    return  # released normally (or a newer press owns it)
                if self._ptt_latched:
                    return  # became hands-free: the key is meant to be up
            if self._typing_active:
                up_polls = 0
                continue
            reads = ptt_key_reads()
            if self._typing_seq != seen_seq:
                seen_seq = self._typing_seq
                up_polls = 0
                kept = [s for s in sources if reads.get(s) is True]
                dropped = [s for s in sources if s not in kept]
                if dropped:
                    self._unreliable_key_sources.update(dropped)
                    print(
                        f"[ptt] key source(s) {','.join(dropped)} changed after "
                        f"live typing; no longer trusted (still watching: "
                        f"{','.join(kept) or 'none'})",
                        flush=True,
                    )
                    sources = kept
                    with self._ptt_lock:
                        if self._ptt_gen == gen:
                            self._ptt_key_source = ",".join(sources) or None
                    if not sources:
                        return
                continue
            if all(reads.get(s) is False for s in sources):
                up_polls += 1
            else:
                up_polls = 0
            if up_polls >= PTT_WATCHDOG_UP_POLLS:
                print("[ptt] key-up event missed; stopping recording", flush=True)
                self._hotkeys.reset_ptt()
                self._on_ptt_up()
                return

    def _recover_wedged_mic(self) -> None:
        """A stream close/open hung in CoreAudio and the stream was abandoned
        — still holding the mic open. It can't be closed from this process,
        so restart the app to release the microphone."""
        self._restart_app(
            "Microphone stuck open",
            "The audio system wedged the mic stream.",
            "[recorder] mic stream wedged open; restarting to release it",
        )

    def _restart_app(self, title: str, message: str, log_line: str) -> None:
        """Relaunch the bundled app (sticky ⚠ from a source checkout): the
        recovery of last resort for a state this process can't get out of."""
        if self._restarting:
            return
        self._restarting = True
        print(log_line, flush=True)
        if not bundle.is_bundled():
            self._warn(title, f"{message} Quit and relaunch to recover.", sticky=True)
            return
        _notify(title, f"{message} Restarting CodeWithVoice.")
        from Foundation import NSBundle

        app_path = str(NSBundle.mainBundle().bundlePath())
        # Relaunch through LaunchServices (keeps the bundle's TCC identity)
        # once this process is gone; `open` would just re-activate us if we
        # were still alive.
        subprocess.Popen(
            [
                "/bin/sh",
                "-c",
                'while kill -0 "$1" 2>/dev/null; do sleep 0.2; done; open "$2"',
                "relaunch",
                str(os.getpid()),
                app_path,
            ],
            start_new_session=True,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        # Hard exit: a thread may be deadlocked inside CoreAudio, so a graceful
        # shutdown could hang; process exit is what releases the device.
        threading.Timer(1.0, os._exit, args=(0,)).start()

    # ---------- background checks ----------

    def _device_watch_loop(self) -> None:
        """Keep PortAudio's device list current while idle.

        PortAudio never notices devices coming or going (see
        recorder.refresh_devices), so poll CoreAudio and re-scan when it
        changes — then the first press after plugging in a mic already works
        and the Microphone menu stays accurate. Recorder.start() repeats the
        check, so a change that lands while we're busy is still caught.
        """
        while True:
            time.sleep(DEVICE_POLL_SECONDS)
            try:
                if not recorder_mod.devices_changed():
                    continue
                with self._ptt_lock:
                    busy = self._ptt_state != "idle"
                if busy or self._interview is not None:
                    continue
                refreshed = recorder_mod.refresh_devices()
            except Exception as e:  # noqa: BLE001
                print(f"[devices] watch failed: {e}", flush=True)
                continue
            if refreshed is None:
                print(
                    "[devices] re-scan hung (audio system wedged?); "
                    "device watching stopped",
                    flush=True,
                )
                return
            if not refreshed:
                continue  # playback or an open in progress; retry next poll
            print("[devices] audio devices changed; re-scanned", flush=True)
            AppHelper.callAfter(self._rebuild_mic_menu)
            if self._mic_error:
                # The ⚠ on screen was a mic-open failure and the device list
                # is fresh now: don't make the user press again to clear it.
                self._mic_error = False
                self._set_title(ICON_IDLE)
                self._set_status_ready()

    def _health_loop(self) -> None:
        """Catch PTT states that have outlived every bound in the code."""
        while True:
            time.sleep(HEALTH_INTERVAL)
            with self._ptt_lock:
                state = self._ptt_state
                age = time.monotonic() - self._ptt_state_since
                source = self._ptt_key_source
            action = stuck_action(state, age, source)
            if action == "restart-starting":
                self._restart_app(
                    "Dictation stuck",
                    "Opening the microphone never finished.",
                    f"[health] stuck in 'starting' for {age:.0f}s; restarting",
                )
            elif action == "restart-finishing":
                self._restart_app(
                    "Dictation stuck",
                    "Transcribing the last recording never finished.",
                    f"[health] stuck in 'finishing' for {age:.0f}s; restarting",
                )
            elif action == "stop-recording":
                print(
                    f"[health] recording for {age:.0f}s with no readable key "
                    "state; stopping it (missed key-up?)",
                    flush=True,
                )
                self._hotkeys.reset_ptt()
                self._on_ptt_up()

    def _on_stream_hypothesis(self, text: str) -> None:
        self.overlay.set_preview(("✎ " + text) if self._ptt_command else text)

    def _on_ptt_command(self) -> None:
        # Runs on pynput's event-tap thread: set a flag, nothing else.
        if not self.config.get("command_mode", False):
            return
        with self._ptt_lock:
            if self._ptt_state not in ("starting", "recording") or self._typed_any:
                return  # too late: words are already in the app
            self._ptt_command = True
        self.overlay.set_preview("✎ Command: say what to do with the selection")

    def _on_stream_delta(self, text: str) -> None:
        if self._ptt_command:
            return  # a Command Mode instruction is never typed
        self._typed_any = True
        self._typing_active = True
        try:
            ok = type_text(text)
        finally:
            self._typing_seq += 1
            self._typing_active = False
        if not ok:
            print("[stream] live typing blocked (secure field?)", flush=True)

    def _on_ptt_cancel(self, reason: str) -> None:
        # Runs on pynput's event-tap thread: flip state and spawn, nothing
        # else (see _on_ptt_up). `reason` is "esc" or "shortcut"
        # (hotkeys.cancel_reason).
        with self._ptt_lock:
            if self._ptt_press_pending:
                self._ptt_press_pending = False  # cancelled before it began
                return
            if self._ptt_state == "starting":
                self._ptt_cancel_pending = True  # _begin_ptt discards
                return
            if self._ptt_state != "recording":
                return
            self._set_ptt_state("finishing")
            streamer, self._streamer = self._streamer, None
        message = "Cancelled" if reason == "esc" else None
        threading.Thread(
            target=self._discard_ptt, args=(streamer, message), daemon=True
        ).start()

    def _discard_ptt(self, streamer: StreamingTranscriber | None, message: str | None) -> None:
        """End a recording without transcribing it (state is "finishing")."""
        self._ducker.restore()
        try:
            if streamer:
                streamer.stop()
            try:
                self.recorder.stop()
            except Exception as e:  # noqa: BLE001
                print(f"[ptt] discard: recorder stop failed: {e}", flush=True)
            print("[ptt] recording discarded", flush=True)
            self._set_title(ICON_IDLE)
            if message:
                self.overlay.show_message(message)
            else:
                self.overlay.hide()
        finally:
            self._go_idle()
            if self.recorder.wedged:
                self._recover_wedged_mic()

    def _go_idle(self) -> None:
        """Return the PTT state machine to idle, then start the press that
        arrived while it was busy, if there is one."""
        with self._ptt_lock:
            self._set_ptt_state("idle")
            pending, self._ptt_press_pending = self._ptt_press_pending, False
        if pending:
            self._on_ptt_down(from_pending=True)

    def _on_ptt_latch(self) -> None:
        # Runs on pynput's event-tap thread: set flags, nothing else. The
        # second tap of a double-tap was released: keep recording hands-free.
        with self._ptt_lock:
            self._ptt_latched = True
            self._ptt_key_source = None  # nothing held: the time cap applies
            recording = self._ptt_state == "recording"
        if recording:
            self.overlay.set_preview(f"Hands-free: tap {ptt_key().label} to stop")

    def _on_paste_last(self) -> None:
        # Runs on pynput's event-tap thread: spawn and return.
        threading.Thread(target=self._paste_last, daemon=True).start()

    def _paste_last(self) -> None:
        """⌃⌥V: paste the most recent dictation again (wrong field, lost
        focus). Falls back to the newest history entry after a relaunch."""
        text = Runtime.last_injected
        if not text and self.config.get("history", True):
            try:
                rows = history.search(limit=1)
                text = rows[0]["final"] if rows else None
            except Exception as e:  # noqa: BLE001
                print(f"[history] read failed: {e}", flush=True)
        if not text:
            self.overlay.show_message("Nothing to paste yet", seconds=2.0)
            return
        wait_modifiers_released()  # ⌃⌥ still held would turn ⌘V into ⌃⌥⌘V
        if inject_text(text):
            self.overlay.show_done()
        else:
            self._warn("Paste blocked", "Likely a secure field. Text left on clipboard.")

    def _on_ptt_up(self) -> None:
        # Runs on pynput's event-tap thread: do nothing slow here. Stopping
        # the stream can block (recorder.stop bounds a CoreAudio deadlock at
        # STOP_TIMEOUT_SECONDS), and a blocked tap callback freezes every
        # hotkey until it returns.
        with self._ptt_lock:
            if self._ptt_press_pending:
                self._ptt_press_pending = False  # released before it began
                return
            if self._ptt_state == "starting":
                # Mic still opening: let _begin_ptt run the finish path.
                self._ptt_release_pending = True
                return
            if self._ptt_state != "recording":
                return
            self._set_ptt_state("finishing")
            streamer, self._streamer = self._streamer, None
        self._set_title(ICON_BUSY)
        self.overlay.show_busy()
        threading.Thread(target=self._finish_ptt, args=(streamer,), daemon=True).start()

    def _finish_ptt(self, streamer: StreamingTranscriber | None) -> None:
        self._play_cue(SOUND_STOP)
        self._ducker.restore()
        try:
            try:
                wav = self.recorder.stop()
            except Exception as e:  # noqa: BLE001
                if streamer:
                    streamer.stop()
                self._warn("Recording error", str(e))
                return

            clipped = self.recorder.clipped
            if _wav_seconds(wav) < MIN_DICTATION_SECONDS:
                # A tap, not a dictation: nothing to transcribe, and nothing
                # worth announcing.
                if streamer:
                    streamer.stop()
                self._set_title(ICON_IDLE)
                self.overlay.hide()
                return

            self._asr_and_inject(wav, clipped, streamer)
        finally:
            self.overlay.settle()
            self._go_idle()
            if self.recorder.wedged:
                self._recover_wedged_mic()

    def _asr_and_inject(
        self, wav: bytes, clipped: bool, streamer: StreamingTranscriber | None
    ) -> None:
        if streamer:
            streamer.stop()  # joins the worker; no further deltas after this
        try:
            with self._engine_lock:
                text = asr.transcribe_wav_bytes(wav)
        except Exception as e:  # noqa: BLE001
            self._warn("ASR failed", str(e))
            return

        text = (text or "").strip()
        if not text:
            self._flash_title(ICON_EMPTY)
            self.overlay.show_message("No speech detected")
            return

        self._ai_fell_back = False
        raw_text = text
        if self._ptt_command and not self._typed_any:
            self._run_command(text, _wav_seconds(wav))
            return

        if streamer and not streamer.preview_only and self._typed_any:
            tail = streamer.finalize(text)
            ok = type_text(tail)
            full_text = " ".join(streamer.committed_words)
            if tail:
                full_text += tail
        else:
            if streamer is None or streamer.preview_only:
                # Live typing is off: nothing has been typed yet, so the
                # whole transcript can be cleaned up before it is pasted.
                text = self._clean_up(text)
                if not text.strip():
                    # Nothing left (the recording was only "um"): type nothing.
                    self._set_title(ICON_IDLE)
                    self.overlay.hide()
                    return
            ok = inject_text(text)
            full_text = text

        if ok and self.config.get("save_clips", False):
            try:
                clips.save(wav, full_text)
            except Exception as e:  # noqa: BLE001
                print(f"[clips] save failed: {e}", flush=True)

        if ok:
            Runtime.last_injected = full_text
            self._remember(full_text, raw_text, _wav_seconds(wav), "dictation")
            self._set_status_ready()
            self._flash_title(ICON_OK)
            if self._ai_fell_back:
                # Typed, but without the AI edit the user asked for.
                self.overlay.show_notice("✓ Typed with basic cleanup (AI unavailable)")
            else:
                self.overlay.show_done()
            if clipped:
                _notify("Clip cut at 30s", "Long dictation truncated.")
        else:
            self._warn("Paste blocked", "Likely a secure field. Text left on clipboard.")

    def _clean_up(self, raw: str) -> str:
        """Transcript -> text to paste (Live typing off). AI edit when it is
        on and allowed for the frontmost app; the rule-based stages otherwise
        and whenever the model fails."""
        style = ai_edit.style_for(context.frontmost_bundle_id(), self.config.get("styles"))
        if self.config.get("ai_edit", False) and style != ai_edit.STYLE_OFF:
            self.overlay.show_busy("Polishing")
            t0 = time.time()
            try:
                text = replacements.apply(raw, replacements.load(replacements.DICTIONARY_PATH))
                terms = vocabulary.load_terms() + replacements.targets(replacements.DICTIONARY_PATH)
                text = ai_edit.edit(text, style, terms[:60], **self._llm_options())
                text = replacements.expand_snippets(
                    text, replacements.load(replacements.SNIPPETS_PATH)
                )
                print(f"[ai] edit in {time.time() - t0:.2f}s (style {style})", flush=True)
                self._set_ai_error(None)
                return text
            except llm.LLMError as e:
                print(f"[ai] edit failed after {time.time() - t0:.2f}s: {e}", flush=True)
                self._set_ai_error(str(e))
                self._ai_fell_back = True
        return pipeline.run(raw, CLEANUP_STAGES, self.config)

    def _remember(self, final: str, raw: str, seconds: float, mode: str) -> None:
        """Add a dictation to the local history, when history is on."""
        if not self.config.get("history", True):
            return
        try:
            history.add(
                final,
                raw=raw,
                app=context.frontmost_bundle_id(),
                seconds=seconds,
                mode=mode,
                days=int(self.config.get("history_days", history.DEFAULT_DAYS)),
            )
        except Exception as e:  # noqa: BLE001
            print(f"[history] save failed: {e}", flush=True)

    def _run_command(self, instruction: str, seconds: float = 0.0) -> None:
        """Command Mode: apply the spoken instruction to the selected text and
        paste the result over it."""
        self.overlay.show_busy("Editing")
        selection = grab_selection()
        if not selection:
            self._set_title(ICON_IDLE)
            self.overlay.show_message("Select text first", seconds=2.5)
            return
        t0 = time.time()
        try:
            result = ai_edit.command(selection, instruction, **self._llm_options())
        except llm.LLMError as e:
            self._set_ai_error(str(e))
            self._warn("Command failed", str(e))
            return
        self._set_ai_error(None)
        print(f"[ai] command in {time.time() - t0:.2f}s", flush=True)
        if inject_text(result):
            Runtime.last_injected = result
            self._remember(result, instruction, seconds, "command")
            self._set_status_ready()
            self._flash_title(ICON_OK)
            self.overlay.show_done()
        else:
            self._warn("Paste blocked", "Likely a secure field. Text left on clipboard.")

    # ---------- speak flow ----------

    def _on_speak(self) -> None:
        if not self._engines_ready:
            self._not_ready_notice()
            return
        text = grab_selection() or Runtime.last_injected
        if not text:
            _notify(
                "Nothing to speak", "Select text or dictate first."
            )
            return
        self._set_title(ICON_BUSY)
        threading.Thread(target=self._tts_and_play, args=(text,), daemon=True).start()

    def _on_spool_text(self, text: str) -> None:
        """Speak text dropped into the spool dir (runs on the watcher thread).

        Muting drops the request rather than queueing it: the watcher has
        already consumed the file, and a backlog of stale summaries playing
        on unmute is worse than silence.
        """
        if self.config.get("mute_summaries", False):
            return
        text = clean_for_speech(text)
        if not text:
            return
        self._set_title(ICON_BUSY)
        self._tts_and_play(text)

    def _tts_and_play(self, text: str) -> None:
        try:
            with self._engine_lock:
                samples, sr = tts.synthesize(
                    text, voice=self.config.get("voice", DEFAULT_VOICE)
                )
        except Exception as e:  # noqa: BLE001
            self._warn("TTS failed", str(e))
            return
        self._set_status_ready()
        self._set_title(ICON_IDLE)
        play_async(tts.to_wav_bytes(samples, sr))


def main() -> None:
    logutil.install_timestamps()
    VoiceBarApp().run()


if __name__ == "__main__":
    main()
