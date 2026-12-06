# Reference

## Hotkeys

| Hotkey | Action |
|---|---|
| **Right Option** (hold) | Push-to-talk. Records for as long as it is held (no time limit). With live typing on, confirmed words are typed during the hold; the remainder is typed on release. With live typing off, the full transcript is pasted on release. |
| **Right Option** (double-tap) | Hands-free: recording continues with the key up; tap once more to finish. Stops by itself after 10 minutes. Can be turned off. See [Dictate hands-free](../guide/dictate-hands-free.md) |
| **Right Shift** (while holding Right Option) | Command Mode, when enabled: the recording becomes an instruction applied to the selected text. See [AI edit and Command Mode](../guide/ai-edit.md) |
| **Esc** (while holding Right Option) | Cancels the recording. Nothing more is typed; the Flow Bar shows `Cancelled`. Words live typing already typed stay |
| **⌃⌥V** | Paste the last dictation again (for when it went to the wrong place). After a relaunch it uses the newest history entry |
| **⌃⌥S** | Speak the current selection through Kokoro. With no selection, re-speaks the last injected dictation. |

Right Option is the default dictation key; **Settings… → Dictation** offers
Right Command, Right Control, and F13–F15 instead, and everything in the table
follows the key you choose.

The dictation key is usually also an ordinary modifier key, so the app tells dictation
apart from other uses:

- **Shortcuts.** If you press another key within 1 second of pressing Right
  Option (Option+arrow, Option+E for an accent), the recording is cancelled
  silently and nothing is typed.
- **Taps.** A press too short to contain speech (under 0.3 s of audio) is
  discarded without being transcribed.
- **Mic wake-up.** The MacBook microphone delivers about half a second of
  silence and then a pop when it starts. That part is removed from every
  recording, so start speaking a moment after you press the key; words spoken
  in the first half second are not captured.

Before version 0.5.1 a brief tap recorded only the wake-up silence and pop,
and whisper turned that into "Thank you." or "Bye." typed into the focused
app.

## Menu bar

Title characters:

| Title | State |
|---|---|
| `⏳` | Loading models (startup) or transcribing |
| `●` | Idle, ready |
| `🟡` | Idle, but an AI feature is on and Claude cannot be reached. Dictation still works with the rule-based cleanup. The `Status:` menu item shows the reason; the dot returns to `●` after the next successful AI call or when the AI features are turned off |
| `🔴` | Recording (push-to-talk) |
| `🎙` | Recording an interview (hands-free, long-form) |
| `✓` | Injected/saved successfully (flashes briefly) |
| `∅` | Transcript came back empty (flashes briefly) |
| `⚠` | Error — permission missing or engine failure. Flashes for transient errors; stays up after a microphone open failure or engine-load failure until a later flow succeeds. The `Status:` menu item shows the reason |

Menu items:

| Item | Behavior |
|---|---|
| `Status: …` | `loading models…` → `ready (Ns load)` / `load failed — <reason>`; shows elapsed time + word count while an interview records. After any error it keeps `<error> — <reason>` until the next successful dictation/speak clears it |
| `Start/Stop interview recording` | Toggles hands-free long-form recording to a saved transcript (no typing into apps); see the [guide](../guide/record-interviews.md) |
| `Microphone` | Input device: `System default` (follows macOS) or a named device; persisted. The list updates when devices are plugged in or removed. If the chosen device is unplugged it shows as `(not connected)` and recording uses the system default until it returns |
| `Live typing` | Toggles streaming commits; persisted |
| `Mute summaries` | Silences spoken Claude Code summaries (the spool path); ⌃⌥S speak-selection still works. Persisted |
| `Settings…` | Opens the [settings window](#settings-window) |
| `History…` | Opens the settings window on the History tab |
| `Copy diagnostics` | Copies a plain-text report to the clipboard: version, permissions, dictation state, audio devices, key-state readings, memory, and the last 150 log lines. The log holds timings and errors only, never dictated text |
| `Quit` | Stops hotkey listeners and exits |

## Settings window

**Settings…** in the menu opens a window with every setting. A change applies
immediately and is saved to the [configuration file](#configuration-file).

| Tab | What it holds |
|---|---|
| General | Start at login (installed app only), Flow Bar, hide the Flow Bar from screen sharing, sounds, lower the volume while dictating, speaking voice, mute spoken summaries |
| Dictation | Dictation key, hands-free double-tap, microphone, language, speech model, Live typing |
| Text cleanup | Remove filler words, spoken punctuation, numbered lists. See [Clean up dictated text](../guide/clean-up-dictation.md) |
| Words | Editors for the vocabulary, the dictionary, and snippets |
| AI | AI edit, Command Mode, AWS profile / region / model, a connection test, and the style used for each app. See [AI edit and Command Mode](../guide/ai-edit.md) |
| History | Past dictations with search, copy, and delete; totals; whether to keep history and for how long |
| Permissions | Whether Microphone, Input Monitoring, and Accessibility are allowed, with a button that opens each pane in System Settings |
| About | Version, status line, log file location, and the switch for saving benchmark clips |

The window opens by itself on the Permissions tab when the app starts and one
of the three permissions is missing.

### History

When **Keep history** is on (the default), each dictation is recorded in
`~/.local/state/codewithvoice/history.db` on this Mac: the text that was
typed, the raw transcript behind it, the app it went to, and the recording
length. Entries older than the retention period (30 days by default) are
deleted as new ones arrive. Turn **Keep history** off to stop recording;
**Delete all** removes what is stored. History never leaves the Mac and is not
included in **Copy diagnostics**.

## Configuration file

`~/.config/codewithvoice/config.json` — written on change, merged over
defaults at startup.

| Key | Type | Default | Meaning |
|---|---|---|---|
| `voice` | string | `"af_heart"` | Kokoro voice for TTS |
| `live_typing` | bool | `true` | Type confirmed words during dictation |
| `mute_summaries` | bool | `false` | Suppress spoken Claude Code summaries (spool path) |
| `input_device` | string or `null` | `null` | Microphone name; `null` follows the macOS default input |
| `overlay` | bool | `true` | Show the Flow Bar overlay during dictation |
| `overlay_hidden_from_capture` | bool | `true` | Exclude the Flow Bar from screen shares, recordings, and screenshots. Read at launch |
| `sounds` | bool | `false` | Start/stop sound cues |
| `asr_model` | string | `"mlx-community/whisper-small-mlx-q4"` | Hugging Face repo of the whisper model |
| `language` | string | `"en"` | Whisper language code, or `"auto"` to detect per clip |
| `save_clips` | bool | `false` | Save dictation audio + text for benchmarking |
| `ptt_key` | string | `"alt_r"` | Dictation key: `alt_r`, `cmd_r`, `ctrl_r`, `f13`, `f14`, `f15` |
| `hands_free` | bool | `true` | A double-tap of the dictation key starts a hands-free recording |
| `duck_audio` | bool | `false` | Lower the system volume during a recording, then restore it |
| `history` | bool | `true` | Keep a local history of dictated text |
| `history_days` | int | `30` | Delete history entries older than this many days |
| `remove_fillers` | bool | `true` | Drop "um", "uh", "er" and a parenthetical "you know" |
| `spoken_punctuation` | bool | `true` | Turn "new line", "comma", "question mark", … into the symbol |
| `format_lists` | bool | `true` | Turn "One, … Two, …" into a numbered list |

| `ai_edit` | bool | `false` | Polish pasted dictation with Claude |
| `command_mode` | bool | `false` | Right Option + Right Shift edits the selection by voice |
| `ai_aws_profile` | string or `null` | `null` | AWS profile used to call Bedrock; `null` uses the default credentials |
| `ai_aws_region` | string | `"us-east-1"` | Bedrock region |
| `ai_model` | string | `"us.anthropic.claude-haiku-5-5"` | Bedrock model ID |
| `styles` | object | `{}` | App bundle id → `neutral`, `formal`, `casual`, `code`, or `off` |

The three cleanup rules run only when `live_typing` is `false`. Two more files
live beside the config file, both with one `phrase -> replacement` rule per
line and `#` for comment lines: `dictionary.txt` (corrections) and
`snippets.txt` (trigger phrase to longer text; `\n` is a line break).

The vocabulary lives beside the config file, in
`~/.config/codewithvoice/vocabulary.txt`: one term per line, `#` starts a
comment. The terms are passed to whisper as its initial prompt.

## Flow Bar

A small pill at the bottom center of the screen that has keyboard focus. It
appears while you dictate and hides itself afterwards.

| Shows | When |
|---|---|
| Moving bars | Listening. The bars follow the microphone level, so flat bars while you speak mean the wrong mic or a muted one |
| Bars plus text | The words whisper hears so far. Long text keeps the newest words and drops the start (`… newest words`) |
| Three pulsing dots | Transcribing after you release the key |
| `✓` | Text was typed or pasted |
| `No speech detected` | The recording was empty or silent |
| Yellow pill | The text was typed, but with the rule-based cleanup because Claude could not be reached |
| Red pill with `⚠ <title>` | An error, for 5 seconds. The reason stays in the `Status:` menu item |

The pill never takes keyboard focus and clicks pass through it. It shows on
every Space and over full-screen apps. By default it is excluded from screen
capture, so it does not appear in screen shares, recordings, or screenshots;
set `overlay_hidden_from_capture` to `false` and relaunch to change that.

The preview text is a live guess and can change between passes. What gets
typed is unchanged: with live typing on, confirmed words are still typed as
you speak; with live typing off, the preview shows in the pill and the full
transcript is pasted on release.

## Models

| Role | Model | Size | Source |
|---|---|---|---|
| ASR (default) | `mlx-community/whisper-small-mlx-q4` | ~200 MB | Hugging Face, downloaded on first run |
| ASR (optional) | `mlx-community/whisper-large-v3-turbo-q4`, `mlx-community/whisper-large-v3-turbo` | ~470 MB, ~1.6 GB | Downloaded when first picked under `Speech model` |
| TTS | `hexgrad/Kokoro-82M` | ~330 MB | Hugging Face, downloaded on first run |

Whisper sometimes invents a short phrase over silence or steady noise; the
turbo models answer a second of silence with "Thank you." at full confidence.
So when a transcript is three words or fewer, the app checks that the audio
has bursts of sound standing out from its own background, as speech does. If
not, the transcript is dropped and the Flow Bar shows `No speech detected`
(log: `[asr] dropped a short phrase heard over steady noise or silence`).
Longer transcripts are never dropped by this check.

Constants: audio is delivered at 16 kHz mono (`recorder.py`), TTS output is
24 kHz (`engine/tts.py`), and recording is uncapped by default
(`recorder.py:MAX_SECONDS = None`; set a float to re-arm an auto-stop timer).

Some USB/conferencing mics (e.g. Anker PowerConf) reject opening at 16 kHz
with CoreAudio error `-10851` and capture silence. `Recorder` detects the
failed open, falls back to the device's native rate (often 48 kHz), and
resamples to 16 kHz on read — so every consumer still sees 16 kHz mono. The
fallback is remembered per device until the next device re-scan, so later
presses open at the native rate directly.

PortAudio reads the list of audio devices once, at launch. If a device comes
or goes later (iPhone Continuity mic, AirPods, a USB mic, Teams/Zoom virtual
devices re-registering), the app's copy goes stale and every mic open fails
(`Internal PortAudio error [PaErrorCode -9986]`), which used to leave a sticky
`⚠` until relaunch. The app now keeps its copy current in three ways
(`recorder.py:refresh_devices`):

- **While idle:** every 3 s it compares CoreAudio's live device list with
  PortAudio's copy and re-scans on a change (log line
  `[devices] audio devices changed; re-scanned`). This also refreshes the
  `Microphone` menu and clears a `⚠` left by an earlier mic-open failure.
- **On every press:** the same comparison runs just before the mic opens.
- **After a failed open:** if both the 16 kHz and the native-rate open fail,
  it re-scans once and retries (log line `re-scanned audio devices, retrying`).

A re-scan is skipped while spoken audio is playing, while a recording is in
progress, or after a stream has been abandoned (see below). If the open still
fails, the `⚠` stays up and a relaunch recovers.

Every warning (`⚠`) is also written to the log as
`[warn] <title>: <reason>`, so you can find out afterwards which failure fired.

Closing the mic stream is bounded at 3 s (`recorder.py:STOP_TIMEOUT_SECONDS`):
PortAudio's stop call can deadlock against the CoreAudio HAL IO thread, which
used to freeze the app at `🔴` on PTT release and kill all hotkeys. If the
close hangs, the stream is abandoned (the log shows
`[recorder] stream stop hung`) and the audio captured so far is still
transcribed and typed. An abandoned stream keeps the microphone physically open
(the macOS mic indicator stays on) and can't be closed from inside the
process, so the bundled app then **restarts itself** to release the mic (a
*"Microphone stuck open"* notification, log line
`mic stream wedged open; restarting`). From a source checkout it shows a
sticky `⚠` instead — quit and relaunch.

Opening the stream is bounded too, at 5 s (`recorder.py:OPEN_TIMEOUT_SECONDS`):
an abandoned close can keep holding the CoreAudio HAL mutex, and the next open
would block on it forever. A hung open surfaces as a sticky `⚠` with
*"Opening the microphone hung"* instead of silently freezing; like a hung
close, it triggers the automatic restart (or a sticky `⚠` from source). Hotkeys keep
working throughout: the press handler only flips state and hands the mic open
to a background thread, so a wedged open can no longer freeze the event tap.

The mic is only open while Right Option is physically held. Besides the
key-up event, a watchdog reads the key's state every 100 ms during a
recording; if the key reads as up for ~0.3 s — a key-up the event tap missed —
the recording ends through the normal release path (log:
`[ptt] key-up event missed`). No single way of reading the key works on every
setup, so once the mic has opened the app tries five (`hotkeys.py:KEY_SOURCES`:
the hardware and session key state, the Right Option modifier bit in both, and
the generic Option modifier). The watchdog watches every one that sees the key
down (log: `[ptt] watchdog armed via …`) and stops the recording only when all
of them read up. If none sees the key, the log says `key state unreadable`
with all five readings, that recording relies on the key-up event alone, and
it is stopped after 10 minutes as a backstop.

The words live typing sends to your app are synthesized keystrokes, and they
can make some of those readings say "up" while you still hold the key. The
watchdog ignores readings taken while the app is typing and, after each burst
of typing, stops trusting any reading that changed (log:
`key source(s) … changed after live typing; no longer trusted`).

A health check runs every 5 s for states that have outlived every bound in
the code: a mic open still pending after 30 s, or a transcription still
finishing after 3 minutes. Either one logs a `[health]` line and restarts the
bundled app (a sticky `⚠` from a source checkout).

If whisper hasn't run for 2 minutes, a press starts a one-second warm-up pass
in the background (log: `[asr] pre-warmed in …`). Under memory pressure macOS
pages the model out while it sits idle; this pages it back in while you are
still speaking instead of after you release the key.

## Module map

All app code lives in `src/voicebar/`:

| Module | Responsibility |
|---|---|
| `app.py` | rumps app: menu, state machine, PTT and speak flows |
| `engine/asr.py` | whisper transcription + hallucinated-segment filter |
| `engine/tts.py` | Kokoro synthesis |
| `streaming.py` | `StreamingTranscriber` — LocalAgreement-2 live commits |
| `interview.py` | `InterviewSession` — hands-free long-form recording to a saved `.txt`/`.wav` |
| `recorder.py` | `sounddevice` mic capture, uncapped by default, live `snapshot()` / `drain_new()`; device re-scan and mic selection |
| `devices.py` | CoreAudio's live device list (ctypes), used to detect a stale PortAudio list |
| `diagnostics.py` | the `Copy diagnostics` report |
| `logutil.py` | timestamps on every log line |
| `vocabulary.py` | the vocabulary file and the whisper prompt built from it |
| `pipeline.py` | runs the cleanup stages in order; a failing stage is skipped |
| `ai_edit.py` | AI edit and Command Mode: prompts, per-app styles, output checks |
| `settings_window.py` | the settings window (WKWebView showing `ui/settings.html`) and its script-message bridge |
| `settings_api.py` | the requests the settings page can make |
| `history.py` | local dictation history (SQLite) |
| `ducking.py` | lowers and restores the system volume around a recording |
| `permissions.py` | status of the three macOS permissions and links to their panes |
| `llm.py` | Claude Haiku on Amazon Bedrock (Anthropic SDK); every failure is an `LLMError` |
| `context.py` | bundle id of the frontmost app |
| `cleanup.py` | the cleanup rules: fillers, spoken punctuation, numbered lists |
| `replacements.py` | `dictionary.txt` and `snippets.txt`: parsing, matching, caching |
| `clips.py` | opt-in saving of dictation clips for benchmarking |
| `overlay.py` | the Flow Bar: floating pill with mic waveform, live preview, and status |
| `hotkeys.py` | `pynput` listeners: Right Option PTT, ⌃⌥S |
| `inject.py` | `inject_text()` paste path, `type_text()` keystroke path |
| `selection.py` | `grab_selection()` — synthesized ⌘C with clipboard restore |
| `spool.py` | speak-request spool dir watcher + `submit()` |
| `speech_clean.py` | markdown-to-speech text cleanup |
| `speak_cli.py` | `codewithvoice-speak` command |
| `playback.py` | speaker output |
| `state.py` | config load/save, runtime state |

## Speak spool

`~/.local/state/codewithvoice/speak/` — drop a UTF-8 `.txt` file here and a
running bar app speaks it (write to a dotfile first, then rename, for
atomicity — or just use `codewithvoice-speak`). Watched every 0.5 s once
models are loaded. Requests older than 30 s (`spool.py:MAX_AGE_SECONDS`) are
discarded unheard — so a backlog that piled up while the app was closed is
drained silently on launch rather than spoken in a flood, and summaries that
arrive faster than they can be spoken don't queue up. `hooks/speak-summary.py`
is a Claude Code Stop hook that feeds this; see the
[guide](../guide/claude-code-voice.md).

## Interview transcripts

`~/Documents/codewithvoice-interviews/` — each session writes a pair named
`interview_YYYY-MM-DD_HH-MM-SS`:

- `…​.txt` — the transcript, one timestamped line per ~30 s window
  (`[m:ss] text`), appended live as the interview runs.
- `…​.wav` — the raw 16 kHz mono audio, flushed continuously so it survives a
  crash or quit even if transcription is incomplete.

Audio is transcribed in `CHUNK_SECONDS` (30 s) windows rather than one final
pass, so memory stays flat regardless of interview length. Near-silent windows
are skipped to avoid hallucinated text over a candidate's thinking pauses.

## Logs

Running from a source checkout, log lines go to the launching terminal. The
installed **CodeWithVoice.app** instead writes stdout/stderr to
`~/Library/Logs/CodeWithVoice.log` (Finder launches otherwise discard them) —
check it first when diagnosing a `⚠` or a startup failure. The launcher
rotates the file to `CodeWithVoice.log.old` when it exceeds 5 MB, and each
launch appends a `launcher: <timestamp> pid <n> start` marker.

Every line the app prints starts with a local timestamp
(`2026-12-03 10:09:12 [asr] …`). Lines written by native audio code
(`||PaMacCore (AUHAL)|| …`) have none. **Copy diagnostics** in the menu puts
the last 150 lines on the clipboard together with the app's state.

## Commands

```bash
make install   # uv sync (venv + all dependencies)
make run       # run the app in the foreground
make smoke     # in-process ASR + TTS engine test, no desktop session needed
make test      # unit tests (pytest; no mic, model, or desktop session needed)
make espeak    # brew install espeak-ng
make docs      # serve this documentation site locally
```

Installed commands (`uv run …` from the repo, or on PATH in the venv):

```bash
codewithvoice                 # the menu-bar app (same as make run)
codewithvoice-speak "text"    # queue text for the running app to speak
echo "text" | codewithvoice-speak   # …or from stdin
```
