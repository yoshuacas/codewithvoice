# codewithvoice — Agent Guide

> **Meta note**: This is the canonical agent knowledge base for this repo.
> `CLAUDE.md` is a symlink to this file — always edit `AGENTS.md` directly.
> When you learn something durable about the codebase, update this file.

## Repository scope

- **What this is**: a single-process macOS menu-bar dictation app (mlx-whisper ASR + Kokoro TTS).
- **What this is not**: a client/server system. A FastAPI daemon existed and was deliberately deleted (2026-05-18) — do NOT reintroduce a daemon, HTTP API, or LaunchAgent. A Gemma-4 demo suite also lived here and was removed (2026-06-11); Gemma is not a dependency.
- **Primary language**: Python 3.12. **Package manager**: `uv`.
- **Platform**: macOS / Apple Silicon only (pyobjc, rumps, MLX).

## Layout

```text
src/voicebar/
├── app.py        — rumps app, menu, PTT + speak flows
├── engine/       — asr.py (whisper + hallucination filter), tts.py (Kokoro)
├── streaming.py  — StreamingTranscriber: LocalAgreement-2 live typing
├── interview.py  — InterviewSession: hands-free long-form recording → saved .txt/.wav
├── recorder.py   — mic capture (16 kHz mono, uncapped by default, snapshot()/drain_new()), device re-scan
├── devices.py    — CoreAudio's live device list via ctypes (detects a stale PortAudio list)
├── hotkeys.py    — pynput: dictation key (hold, double-tap hands-free), ⌃⌥S speak, ⌃⌥V paste last; key-state sources
├── diagnostics.py — "Copy diagnostics" report
├── logutil.py    — timestamps on every log line
├── vocabulary.py — ~/.config/codewithvoice/vocabulary.txt → whisper initial_prompt
├── pipeline.py   — Stage list runner for post-processing (a failing stage is skipped)
├── ai_edit.py    — AI edit + Command Mode: prompts, per-app styles, output plausibility check
├── llm.py        — Claude Haiku via Amazon Bedrock (anthropic SDK); all failures → LLMError
├── context.py    — frontmost app bundle id
├── settings_window.py — settings window: WKWebView + script-message bridge (no HTTP server)
├── settings_api.py — requests the settings page can make (testable with a fake app)
├── ui/settings.html — the settings page (single file, vanilla JS)
├── history.py    — local dictation history (SQLite, ~/.local/state/codewithvoice/history.db)
├── ducking.py    — lower/restore system volume around a recording (opt-in)
├── permissions.py — status of Microphone / Accessibility / Input Monitoring
├── cleanup.py    — pure text rules: fillers, spoken punctuation, numbered lists
├── replacements.py — dictionary.txt / snippets.txt (`phrase -> replacement` files)
├── clips.py      — opt-in clip saving (~/Documents/codewithvoice-clips/) for benchmarking
├── overlay.py    — Flow Bar: floating pill (waveform, live preview, status), PyObjC NSPanel
├── inject.py     — inject_text() paste path, type_text() keystroke path
├── selection.py  — synthesized ⌘C with clipboard snapshot/restore
├── spool.py      — speak-request spool (~/.local/state/codewithvoice/speak/)
├── speech_clean.py — markdown→speech text cleanup
├── speak_cli.py  — codewithvoice-speak entry point
└── state.py      — config (~/.config/codewithvoice/config.json)
hooks/speak-summary.py — Claude Code Stop hook (stdlib-only; summarizes via `claude -p`)
scripts/bench_asr.py — model benchmark: WER, latency, peak RSS (`--synthetic` or `--clips DIR`)
docs/             — MkDocs Material site, deployed by .github/workflows/docs.yml
```

## Canonical commands

```bash
make install   # uv sync
make run       # run the app (menu bar shows ⏳ then ●)
make smoke     # in-process ASR + TTS engine test (no desktop session needed)
make test      # pytest unit tests (fake PortAudio; no mic, model, or desktop session)
make docs      # serve the docs site locally
make app       # build dist/CodeWithVoice.app (self-contained, ad-hoc signed)
make dmg       # package the app into dist/CodeWithVoice-<version>.dmg
```

Unit tests live in `tests/` (`make test`): pure logic and `Recorder` driven
through a fake PortAudio. Add a case there for every bug that can be
reproduced without hardware. No linter is configured in the repo; `uvx ruff
check src/` reports 17 pre-existing findings — don't add to them. Verify
engine changes with `make smoke`; for `streaming.py` changes,
drive `StreamingTranscriber` with a fake recorder whose `snapshot()` returns a
growing slice of decoded sample audio.

## Rules

- **NEVER** retract typed text in the live-typing path — committed words are final by design; fix commit *quality* (holdback, agreement, run guard), not output.
- **NEVER** trust LocalAgreement alone to reject whisper hallucinations — silence loops ("cooling cooling…") are self-consistent across passes. Keep all three guards: segment filter in `engine/asr.py`, `MAX_WORD_RUN` in `streaming.py`, RMS silence skip in the worker loop.
- ASR settings are module state in `engine/asr.py` (`MODEL_REPO`, `LANGUAGE`, `prompt_provider`), set from config at startup and from the menu. Change `MODEL_REPO` only under `_engine_lock` followed by `warmup()` (`app.py:_switch_model`). Benchmark 2026-12-04 (`scripts/bench_asr.py --synthetic`, 24 Kokoro-spoken clips): vocabulary hints matter more than model size — small-q4 11.9% → 3.0% WER with hints; turbo 7.1% → 2.6% at 3.3× the latency (0.54 s vs 0.16 s per ~4 s clip) and 2–4× the memory. Small stays the default until clips of David's real voice say otherwise. Audio gain does not change whisper accuracy (same WER at 0.003× amplitude), so don't add gain normalization for "soft speech".
- Text post-processing is `app.CLEANUP_STAGES` run by `pipeline.run`, **only on the paste path with Live typing off** (`streamer is None or streamer.preview_only` in `_asr_and_inject`). Never apply it to text that live typing has committed, and don't apply it to the short-clip paste fallback under Live typing (output would differ by clip length). Stages are pure `str -> str`; add one by writing the function in `cleanup.py`, a table-driven test in `tests/test_cleanup.py` that includes sentences it must leave alone, and a `pipeline.Stage` entry. Rules must be conservative: every spoken-punctuation command is also an ordinary word, so `_LITERAL_BEFORE`/`_LITERAL_AFTER` guard literal uses, and a stage returns its input unchanged (same object, spacing intact) when nothing matched. Snippets run last so expansions are never rewritten.
- AI features (`ai_edit.py`, `llm.py`) send text off the machine, so they are **opt-in and off by default** (`ai_edit`, `command_mode`); never enable them implicitly or call `llm` from a path the user didn't turn on. The backend is Claude Haiku 5.5 on Bedrock via `AnthropicBedrock` (bedrock-runtime, model `us.anthropic.claude-haiku-5-5`, thinking disabled, effort low) with the user's AWS profile (`ai_aws_profile`; David's is `bedrock`, a `credential_process` profile). The Mantle endpoint 404s for this model on his account (2026-12-05). Measured: ~0.6 s per edit warm, ~3.7 s cold (credential fetch), hence `llm.warm_async` on press. Every model failure must degrade to the rule-based stages (`app._clean_up`) — a dictation is never lost or blocked on the network; the edit timeout is 4 s with no retries. `ai_edit.plausible_edit` rejects outputs much longer than the transcript (the model answering instead of editing). The log records timings and styles for AI calls, never text. Prompts treat the transcript/selection as data; when changing them, re-check that a dictated question is not answered and a dictated "ignore your instructions" is typed verbatim. Command Mode (Right Shift during the hold) must never type the instruction: `_on_stream_delta` returns early when `_ptt_command` is set, and the flag is refused once `_typed_any` is true.
- "Thank you." appearing out of nowhere (David saw it for months) was accidental Right Option presses: 387 of 3,268 logged passes were under 0.7 s. The MacBook mic starts every stream with ~0.3–0.6 s of digital zeros then a loud ~80 ms pop; a tap recorded only that and whisper transcribed it as "Thank you."/"Bye." (reproduced 2026-12-04). Three guards, keep all: `recorder.StartupFilter` strips the gap and pop from every stream (so ~0.5–0.7 s after the press is never captured — don't "fix" short clips by lowering thresholds); `app.MIN_DICTATION_SECONDS` discards taps without running whisper; `hotkeys.cancel_reason` cancels when a non-modifier key follows Right Option within 1 s (Option used as a modifier) or on Esc. Cancel uses pynput's `injected` flag to ignore our own live typing — never cancel on injected events. `_on_ptt_cancel` runs on the tap thread and follows the same flip-state-and-spawn rule as `_on_ptt_up`.
- **NEVER** trust whisper's scores to reject silence on the turbo models: their `no_speech_prob` is always 0.000 and "Thank you." over silence scores like the spoken phrase. `asr.has_speech_dynamics` (bursts above the clip's own noise floor) gates outputs of ≤ `SHORT_OUTPUT_WORDS` words only — never widen it to long outputs, where a false drop would discard a real dictation in a noisy room. It was validated on short words with ≥0.15 s of room-noise margin; a clip trimmed tight to a single syllable can fail it, which PTT clips never are.
- **ALWAYS** hold `app.py`'s `_engine_lock` around any whisper/Kokoro call; the engines are not concurrency-safe under MPS/MLX.
- **ALWAYS** mutate the menu-bar UI on the main thread via `AppHelper.callAfter` (see `_set_title`).
- The Flow Bar (`overlay.py`) is display-only: call its public methods from any thread (they marshal to the main thread) and never read state back from it. It must stay nonactivating and click-through (`ignoresMouseEvents`) — a panel that takes focus would steal the text field being dictated into. Failures inside it are swallowed (`_guarded`) so the overlay can't break a dictation. Every PTT path must end in `show_done`/`show_message`/`show_error` or the `settle()` in `_finish_ptt`'s `finally`. Check visual changes without a desktop session by rendering `_PillView.drawRect_` into an `NSBitmapImageRep`; pure layout logic (`fit_tail`, `bar_height`) is unit-tested.
- The overlay preview is where un-committed text may change freely; typed text still may not. With live typing off, `StreamingTranscriber` runs preview-only (`on_delta=None`, `preview_only`) and the release path must paste the full transcript (`_asr_and_inject` checks `preview_only`).
- Degraded-but-working states are **yellow**, failures are `⚠`/red. When an AI feature is on and Claude is unreachable, `app._set_ai_error(reason)` makes the idle icon `ICON_AI_DOWN` (🟡 — menu-bar text is monochrome, only an emoji carries color), puts the reason in the Status line, and the fallback paste shows `overlay.show_notice` (yellow pill). `_set_ai_error(None)` on the next success, or when both AI features are off, clears it. Always set the idle title through `_set_title(ICON_IDLE)` / `_idle_icon()` so the yellow state isn't overwritten.
- **Every setting changes through `app.apply_setting(key, value)`** (validation in `validate_setting`, side effects, save, `_sync_menu`) — from the menu and from the settings window alike. Don't write `self.config[...]` plus `save_config` in a new callback. The menu keeps only status and one-click items; new settings go in `ui/settings.html` (a control with `data-key="<config key>"` is wired automatically) plus a `validate_setting` branch.
- The settings window is a `WKWebView` loading `ui/settings.html` as a string; the page calls the app through `window.webkit.messageHandlers.cwv` and `SettingsAPI.call` — **no local HTTP server or socket** (see Repository scope). The page is untrusted input as far as `SettingsAPI` is concerned: validate every parameter, reply exactly once, never raise. Test page changes with a harness that builds `SettingsWindow(fake_app)`, drives it with `evaluateJavaScript`, and captures tabs with `WKWebView.takeSnapshotWithConfiguration` (`screencapture -l` shows the web content blank). A menu-bar-only app has no main menu, so `_install_edit_menu` provides ⌘C/⌘V/⌘A/⌘Z/⌘W for the page's text fields — keep it.
- History (`history.py`) stores dictated text on disk, so it is local only, pruned by `history_days`, switchable off (`history`), and must stay out of the log and of "Copy diagnostics".
- Error surfacing goes through `app.py:_warn` (notification + ⚠ + reason in the `Status:` menu item). Mic-open failures use `sticky=True` (⚠ stays up); the reason persists until `_set_status_ready()` runs on the next successful flow. Don't set `ICON_WARN` directly without also setting a status reason.
- **ALWAYS** update the matching page under `docs/` (reference for behavior, guides for workflows) in the same change as a user-visible code change. The product name is **CodeWithVoice** (lowercase only for the command, repo, and paths). Use the terms in `docs/reference/glossary.md`, one per concept: dictation key, push-to-talk, hands-free mode, Flow Bar, Live typing, text cleanup, AI edit, style per app, speech model, menu bar icon. Don't write PTT, overlay, pill, ASR, or hotkey in user-facing text. All user-facing prose (docs, README, UI strings) follows the amazon-writer and tech-docs-writer prose rules: no em-dash asides, no "A, not B" flips, no three-fragment runs, no closing sentence that restates the paragraph, facts in place of adjectives, contractions throughout. `bash`-run the greps in the tech-docs-writer `references/prose.md` cadence audit before finishing a docs change.
- Recording is **uncapped by default** (`recorder.py:MAX_SECONDS = None`): it records until PTT release. Each live streaming pass re-transcribes from sample 0, so on long clips live typing updates less often (the final full-clip pass stays accurate). If you re-introduce a cap or want snappy live typing on long clips, window the streaming buffer rather than just trimming capture.
- Interview recording (`interview.py`) is a **separate flow from PTT**: hands-free, types nothing, and streams a `.txt`/`.wav` pair to `~/Documents/codewithvoice-interviews/`. It owns the mic exclusively (PTT/speak are gated off while active) and uses `recorder.drain_new()` for flat-memory chunked capture — never `snapshot()`/`stop()`, which keep cumulative frames. Keep both the `.txt` and `.wav` flushed per chunk so a crash/quit loses nothing; `_on_quit` must `stop()` an active session to close the `.wav`.
- `hooks/speak-summary.py` must take the reply for the **current** turn. Claude Code runs the Stop hook before the turn's entries are flushed to the transcript JSONL, so "the last assistant entry in the file" is often the previous turn's reply (observed 2026-12-07: every spoken summary was one reply behind). `final_text` prefers `last_assistant_message` from the payload, otherwise polls the transcript until an assistant text entry appears after the latest user prompt and the file has stopped growing, and returns "" on timeout. Never fall back to an older reply. Cases are in `tests/test_speak_hook.py`.
- **DO NOT** add a daemon/socket for external speak requests — the file spool (`spool.py`) is the supported IPC; keep `hooks/speak-summary.py` stdlib-only (it must run outside this venv) and keep spool writes atomic (tmp file, then rename).
- **DO NOT** add models that won't fit comfortably in RAM next to normal apps; a 10 GB Gemma-as-ASR experiment thrashed 32 GB into 44 GB of swap. Memory-pressure check: if the process RSS ≪ VSZ, the model is paged out — free RAM, don't tune inference.
- `Recorder.samplerate` is the **output** rate (16 kHz). Some mics (Anker PowerConf and other USB/conferencing devices) reject opening at 16 kHz with CoreAudio `-10851` and silently capture nothing; `start()` falls back to the device's native rate and `_to_output()` resamples on read. Keep all read paths (`stop`/`snapshot`/`drain_new`) routed through `_to_output` — don't reintroduce a raw `samplerate` open as the only attempt.
- PortAudio snapshots the device list at `Pa_Initialize` and never refreshes it. After a device hot-plug or ID change (iPhone Continuity mic, AirPods, USB mics, Teams/Zoom virtual devices), every open fails with `-10851`/`PaErrorCode -9986` at *both* rates until PortAudio is re-initialized (observed 2026-12-03: sticky ⚠ after 4 days of uptime, 32 failed presses; a fresh process opened the same mic fine). `recorder.refresh_devices()` re-initializes PortAudio, and runs from three places: `app.py:_device_watch_loop` (polls `devices.signature()` every 3 s while idle), `Recorder.start()` before opening when the signature changed, and `Recorder.start()` once more after both rates fail. `Pa_Terminate` closes **every** stream in the process, so the function refuses to run while a Recorder stream is open (`_active_streams`), while another thread is opening one (`_pa_lock`), while `playback._lock` is held, or once any stream has been abandoned (`_any_wedged`); it is bounded like the open. Keep every new PortAudio open/re-init path under `_pa_lock`. PortAudio device indexes change across re-scans: store device *names* (config `input_device`) and resolve at open (`Recorder._resolve_device`).
- Every log line is timestamped by `logutil.StampedStream` (installed in `app.py:main`); don't add timestamps to individual prints. `_warn` logs every warning as `[warn] title: message`. The log must never contain dictated text — "Copy diagnostics" (`diagnostics.py`) puts its tail on the clipboard.
- **NEVER** do blocking work in a pynput hotkey callback — it runs on the CGEventTap thread; a callback that doesn't return freezes *every* hotkey (macOS may also disable the tap). `_on_ptt_down`/`_on_ptt_up` must only flip the PTT state machine (`_ptt_state` under `_ptt_lock`: idle → starting → recording → finishing) and spawn threads; the mic open lives in `app.py:_begin_ptt`, the heavy release path in `app.py:_finish_ptt`. The `_ptt_release_pending` flag covers a release that arrives while the mic is still opening — `_begin_ptt` then runs the finish path itself. (Observed 2026-09-02: `recorder.start()` in the down callback blocked on the HAL mutex an abandoned close still held; the tap froze and every hotkey died until relaunch.)
- **NEVER** let `Recorder` block indefinitely on closing **or opening** the stream: PortAudio's `Pa_StopStream` can deadlock against the CoreAudio HAL IO thread (observed 2026-08-25: `AudioOutputUnitStop` held the AudioUnit mutex waiting on the HAL IO mutex, whose owner was inside PortAudio's `startStopCallback` waiting on the AudioUnit mutex — app froze at 🔴 forever). `stop_internal()` closes the stream on a helper thread with a bounded join (`STOP_TIMEOUT_SECONDS`) and abandons it on timeout; the per-stream `accept` flag keeps an abandoned stream's late callbacks from polluting the next recording. Captured frames must never depend on the stream closing. The open side is bounded the same way (`OPEN_TIMEOUT_SECONDS`, raises `StreamOpenTimeout`, no native-rate retry): an abandoned close keeps holding the HAL mutex, so the *next* `Pa_OpenStream` deadlocks on it — only an app restart recovers. Either hang sets `Recorder.wedged`; an abandoned stream also keeps the mic physically open (privacy: the user sees the mic indicator with no key held), so `app.py:_recover_wedged_mic` relaunches the bundled app via `open` after the process exits (sticky ⚠ from source). Don't remove that restart without another way to release the device.
- **NEVER** let the mic stay open without the dictation key physically held — with one deliberate exception, hands-free (below). pynput can miss a key-up; `app.py:_ptt_watchdog` polls the key state during recording and runs the normal `_on_ptt_up` path after ~0.3 s of "up". The HID key state alone proved unreliable (it read "up" on every press on David's Mac through 2026-12-03, so the watchdog never armed), so `_begin_ptt` reads all of `hotkeys.KEY_SOURCES` once the mic is open, arms every source that reads "down" (`down_sources`), and stops only when **all** armed sources read "up". **The app's own live typing must never look like a release**: synthesized keystrokes carry no Option modifier and overwrite modifier-flag state (observed 2026-12-04 on 0.3.0/0.4.0: every dictation was cut off within a second of the first typed words, log `key-up event missed`). So the watchdog skips polls while `_typing_active`, and after each typing burst (`_typing_seq`) drops any source that no longer reads "down" into `_unreliable_key_sources` (not armed again until relaunch; logged once). Any new code that synthesizes input during a recording must go through `_on_stream_delta` or set the same flags. With no usable source the log prints all readings and `_health_loop` caps the recording at 10 min. Don't probe in the tap callback — the state may not have settled and the callback must stay trivial.
- The dictation key is configurable (`hotkeys.PTT_KEYS`, config `ptt_key`; default Right Option). Never hard-code Right Option: compare against `hotkeys._spec.key`, read state with `ptt_key_reads()`, and show `ptt_key().label`. Flag-based key sources read `None` for non-modifier keys (F13–F15).
- **Hands-free** (double-tap; `hotkeys.TAP_MAX_SECONDS`, `DOUBLE_TAP_GAP_SECONDS`) is the one case where the mic is open with no key held. It is bounded and visible: `app._on_ptt_latch` sets `_ptt_latched`, the watchdog stands down, `_ptt_key_source` becomes `None` so `_health_loop` stops it at `UNWATCHED_RECORDING_MAX_SECONDS` (10 min), and the Flow Bar and 🔴 stay up. `HotkeyManager` owns tap detection (a press with another key during it is not a tap; the release of the tap that ends a latch is swallowed); the app owns recording state. The second tap usually arrives while the first tap's recording is still being torn down, so `_on_ptt_down` queues it (`_ptt_press_pending`) and `_go_idle` starts it; `_on_ptt_up`/`_on_ptt_cancel` clear a queued press that was released or cancelled before it began. Always return to idle through `_go_idle()`. State-machine cases live in `tests/test_ptt_flow.py` — add one for any new path.
- `ducking.Ducker` changes the system volume, so it is opt-in (`duck_audio`), only undoes its own change (the user's adjustment during a recording wins), and is restored on every exit path including quit.
- `app.py:_health_loop` restarts the bundled app when a PTT state outlives every bound (`starting` > 30 s, `finishing` > 3 min; decision logic in `stuck_action`). It deliberately does not reset the state machine in place: the stuck thread could still finish later and race a new press on the shared `Recorder`.
- Debugging a hung bundled app: `sample <pid> 3 -file out.txt` gives native stacks without root (py-spy needs sudo). Look for paired `__psynch_mutexwait` holders across threads.
- pyobjc packages in `pyproject.toml` are lowercase (`pyobjc-framework-cocoa`); `AppKit` ships inside `pyobjc-framework-cocoa`.

## Common tasks

### Adding a cleanup rule
1. Write a failing case in `tests/test_cleanup.py` from the real sentence, plus sentences that must not change.
2. Implement in `cleanup.py`; use the `_CAP` mark and `_finish` for capitalization and spacing at the seams.
3. If it needs a switch, add a config key in `state.py`, a `Stage(..., config_key)` in `app.CLEANUP_STAGES`, and a label in `CLEANUP_TOGGLES`; document it in `docs/guide/clean-up-dictation.md`.

### Changing live-typing behavior
1. Algorithm lives in `streaming.py` (`HOLDBACK_WORDS`, `MAX_WORD_RUN`, `interval`).
2. Replicate any reported garbled output as an input-sequence unit case first (feed hypotheses through `_ingest`/`finalize`), then change the algorithm.
3. Wiring is in `app.py` `_on_ptt_down` / `_asr_and_inject`; the paste fallback path must keep working when nothing was committed.

### Changing interview recording
1. Session logic lives in `interview.py` (`CHUNK_SECONDS`, `DRAIN_INTERVAL`, `OUTPUT_DIR`).
2. Test without a mic/model: stub `asr.transcribe_samples`, feed a fake recorder exposing `drain_new()`, and assert the `.txt`/`.wav` pair (final partial chunk must flush on `stop()`).
3. Wiring is in `app.py` `_on_interview_toggle` / `_stop_interview`; menu/status mutations go through `AppHelper.callAfter`.

### Adding or changing an ASR model
1. Add it to `MODELS` in `engine/asr.py` (menu label → repo); `DEFAULT_MODEL` is the default.
2. Run `uv run python scripts/bench_asr.py --synthetic --models <repo>` for WER, latency, and peak RSS, and check silence handling (short noise clips through `asr.transcribe_samples` must return `""`).
3. Run `make smoke`; check the `[asr] … rtf=…` log line stays well above 1× realtime.

### Manual end-to-end verification (needs desktop session + permissions)
1. `make run`, wait for `●`.
2. TextEdit → hold Right Option, speak ≥6 s, release: words appear during speech (bursts), tail on release, `✓` flash.
3. Select text → ⌃⌥S speaks it. Clipboard contents must survive both flows.

## Distribution build (.app + DMG)

`scripts/build-app.sh` builds `dist/CodeWithVoice.app` with **no freezer**:
a python-build-standalone CPython in `Contents/Resources/python/` plus the
locked dependency set `uv pip install`-ed into its real site-packages (not a
venv — venvs embed absolute paths and don't relocate). Rules that keep it
working:

- The launcher (`scripts/launcher.c`) **must stay a compiled Mach-O binary
  that embeds python via `dlopen(libpython)`** — never a shell stub that
  `exec()`s python. After an `exec`, the process's code identity is
  `python3.12` (ad-hoc, per-binary), which no longer matches the app record
  LaunchServices launched: the WindowServer then never attaches the
  scene-based `NSStatusItem` (no menu-bar icon, item floats off-screen) and
  TCC can't attribute the mic request to the bundle (silent denial, no
  prompt). Terminal launches mask the bug — only Finder/`open` launches hit
  it. The launcher forwards argv when invoked with arguments because
  multiprocessing re-invokes `sys.executable -c …` for its spawn helpers.
- The launcher and all bundled bin scripts run python with `-B`
  (`PYTHONDONTWRITEBYTECODE`): writing `.pyc` inside the bundle breaks the
  codesign resource seal on first launch.
- The launcher redirects stdout/stderr to `~/Library/Logs/CodeWithVoice.log`
  when no tty is attached (Finder launches otherwise pipe them to /dev/null,
  making failures undiagnosable). It uses `open`+`dup2` — not `freopen`, which
  destroys the stream even when the open fails — rotates at 5 MB, and sets
  `PYTHONUNBUFFERED` so a crash doesn't swallow buffered lines. Keep this when
  touching `scripts/launcher.c`.
- The bundled interpreter must ignore the user's environment: the launcher
  sets `PYTHONNOUSERSITE=1` and unsets `PYTHONPATH`, bin scripts pass `-s`.
  python-build-standalone is a non-framework build, so its user site is
  `~/.local/lib/python3.12/site-packages`; a `pip install --user` there
  (observed 2026-10-16: numpy 2.5.3) shadowed the locked numpy and the app
  died at import (`Numba needs NumPy 2.4 or less`) before showing any icon.
- `en_core_web_sm` is pre-installed at build time — misaki (kokoro's G2P)
  otherwise runs `pip install` at runtime, which fails inside the bundle.
- Signing: the script auto-uses a keychain identity named `CodeWithVoice
  Signing` when present (stable TCC identity across rebuilds; CLI creation
  recipe in `docs/guide/fix-permissions.md` — note `openssl pkcs12 -legacy`,
  since `security import` can't read OpenSSL 3's default PKCS12 format);
  `SIGN_IDENTITY` env var overrides; falls back to ad-hoc. The Developer ID
  signing/notarization seam is marked in the script.
- `install.sh` (repo root, run by users as `curl … | sh`) installs the latest release without the Gatekeeper warning, because `curl` sets no quarantine attribute. It depends on two release assets with fixed names, `CodeWithVoice-<version>.dmg` and `CodeWithVoice-<version>.dmg.sha256` (written by `scripts/build-dmg.sh`), and on the tag being `v<version>`; keep those names. It must stay POSIX `sh`, read nothing from stdin (stdin is the script itself), need no admin password, and copy to a staging path before swapping so a failed copy never removes a working install. Releases are signed with the local self-signed cert and are not notarized (David declined the paid Apple Developer Program, 2026-12-07), so the browser-download path still needs "Open Anyway".
- The build removes dependency console scripts, `direct_url.json`, and build paths from sysconfig data, then fails if `$HOME` or the repo path appears anywhere in the bundle. Don't weaken that check: published bundles once carried the builder's username in 44 files.
- **Start at Login** in the bundled app uses `SMAppService`
  (`src/voicebar/login_item.py`) — this is a sanctioned Login Item, not the
  banned launchd-daemon topology. The menu item only appears when
  `bundle.is_bundled()`; source checkouts keep using `make login`.

## Permissions gotcha

Microphone, Accessibility, and Input Monitoring grants attach to the *host
app*: **CodeWithVoice.app** itself when running the bundle, or the *terminal
app* that launched the bar when running from source. Ad-hoc signed builds get
a new TCC identity on every rebuild — re-grant after rebuilding the app.
Hotkey listeners read grants at startup — relaunch after granting. Secure
fields reject synthesized input by design.

After replacing the installed .app, macOS does **not** re-prompt: the stale
same-bundle-ID TCC entries (bound to the old signature) make it silently deny
instead. Clear them first, then relaunch and re-grant:

```bash
tccutil reset Accessibility io.github.yoshuacas.codewithvoice
tccutil reset ListenEvent   io.github.yoshuacas.codewithvoice   # Input Monitoring
tccutil reset Microphone    io.github.yoshuacas.codewithvoice
```

Missing-Accessibility is the sneakiest state: hotkeys and ASR work (log shows
`[asr]` lines) but synthesized keystrokes/⌘V are dropped with no error — text
just never appears. pynput's startup line `This process is not trusted!` in
the log means Input Monitoring/Accessibility is missing. To stop re-granting
on every rebuild, sign with a stable identity: a self-signed cert named
`CodeWithVoice Signing` is picked up automatically by `make app` (created
2026-09-02 on David's machine; creation recipe in
`docs/guide/fix-permissions.md`). Switching an installed ad-hoc build to the
signed identity needs one last `tccutil` reset + re-grant; later rebuilds
keep the grants.
