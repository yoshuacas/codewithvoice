# Plan: make CodeWithVoice wonderful (Wispr Flow parity, local-first)

Status: draft, 2026-12-03. Reference: Wispr Flow (wisprflow.ai/features).

## Goal

Hold a key, talk naturally (ums, restarts, "actually make that 3"), let go,
and polished text appears in whatever app you're in, formatted for that app.
It's fast, never gets stuck, and you can always see what it's doing.

Constraints that stay (from AGENTS.md): single process, no daemon or HTTP
server, local-first, models must fit comfortably in RAM, committed live-typed
words are never retracted.

## Where we are

| Area | Today | Gap vs Flow |
|---|---|---|
| Reliability | Mic can wedge or go stale (fixed 2026-12-03, not shipped); key-up watchdog never arms | Must be boringly reliable |
| Feedback | Menu-bar glyph only (●🔴⏳✓⚠) | Flow Bar overlay: waveform, state, errors in place |
| Accuracy | whisper-small q4, English only | Better model, vocabulary hints, 100+ languages |
| Cleanup | Raw whisper text | Filler removal, self-corrections, lists, punctuation |
| Personalization | None | Dictionary, snippets, per-app styles |
| Editing | None | Command Mode: select text and say "make this friendlier" |
| Modes | Hold Right Option only | Hands-free toggle, cancel, paste-last, configurable hotkey |
| History | `last_injected` in memory | Searchable local history, re-paste |
| Settings | Menu toggles + JSON | Settings window, onboarding for permissions |
| Dev features | None | camelCase/snake_case, file names from the IDE |

## Architecture change (do first, inside phase 0)

`app.py` (600 lines) mixes UI, PTT state machine, and the pipeline. Split it so
each feature below is a small, testable stage:

```text
capture (recorder) → ASR (engine/asr) → postprocess chain → inject
                                          ├─ dictionary replacements
                                          ├─ snippets
                                          ├─ rule-based cleanup
                                          ├─ LLM edit (optional, per style)
                                          └─ dev formatting (code apps)
```

- `pipeline.py`: `Utterance` (audio, raw text, app context, final text) and an
  ordered list of `Stage` callables; each stage is pure text→text plus context.
- `context.py`: frontmost app bundle id, focused-field info via the AX API.
- `overlay.py`: the Flow Bar (phase 1).
- `history.py`: SQLite store (phase 6).
- Add `pytest` with unit tests for every pure stage and the PTT state machine
  (there's no test suite today; the stages make one cheap).

## Phase 0: trustworthy foundation (about 1 week)

**Status 2026-12-03: built and installed as 0.3.0.** Items 1–6 are done; item 7
got the on-press pre-warm (measure whether it's enough). Verified live: the
device watcher re-scanned when a test device was added and removed. Still
open: (a) confirm on a real key press that the watchdog arms (look for the
absence of `key state unreadable` in the log), (b) the exit criterion below,
(c) the `pipeline.py` split, deferred to Phase 3 when the first stages exist
(`tests/` and `make test` landed now).

1. Ship the 2026-12-03 device re-scan fix; rebuild and install.
2. Listen for CoreAudio device changes (`kAudioHardwarePropertyDevices`,
   `kAudioHardwarePropertyDefaultInputDevice`) and re-scan proactively when
   idle, so the first press after a change already works.
3. Microphone picker in the menu (System default + each input device), saved in config.
4. Fix the key-up watchdog: it logs `key state unreadable` on every press.
   Probe with `kCGEventSourceStateCombinedSessionState` and/or read the
   modifier flags (`CGEventSourceFlagsState`, `kCGEventFlagMaskAlternate`).
   Verify it arms in the bundled app.
5. Health self-check: a periodic thread that detects stuck states (recording
   longer than N minutes with no key held, finishing longer than 30 s) and
   resets with a logged `[warn]`.
6. Timestamps on every log line; a "Copy diagnostics" menu item (log tail +
   device list + versions + TCC state).
7. Memory: models get paged out under swap pressure, so the first dictation is
   slow. Measure, then pick one: periodic tiny warm-up pass, `mlock` of
   weights, or accept it and show "warming up" in the overlay.

Exit: a week of daily use with zero relaunches.

## Phase 1: the Flow Bar overlay (about 1 week)

**Status 2026-12-03: built and installed as 0.4.0.** Pill with waveform, live
preview, busy/done/error states, hidden from screen capture, Flow Bar and
Sounds menu toggles. Differences from the sketch below: the pill is
click-through, so errors show the title for 5 s and the fix actions stay in
the menu; live typing is unchanged and the preview is shown in addition to it
(decision D4 waits for AI edit). Needs a hands-on dictation test.

A small pill at the bottom center of the screen: a nonactivating `NSPanel`
that floats above all apps, never takes focus, and joins all Spaces.

- States: idle (hidden or a tiny dot), listening (live mic-level waveform),
  transcribing (spinner), done (brief ✓), error (red, with the reason; click
  for details and a fix action such as "Re-scan mics" or "Open Privacy settings").
- Live preview: streaming text shows in the pill instead of being typed. This
  resolves the "never retract" rule: preview freely, paste the final cleaned
  text on release. Classic live typing stays available as an option for
  cleanup-off mode.
- Start/stop sounds (subtle, optional).
- All mutations go through `AppHelper.callAfter` (existing rule).
- Excluded from screen capture by default (`NSWindowSharingNone`), so it never
  appears in screen shares or recordings.

## Phase 2: accuracy (about 1 week)

**Status 2026-12-04: built and installed as 0.5.0.** Done: vocabulary file
(`Edit vocabulary…`), language menu, model menu, opt-in clip saving,
`scripts/bench_asr.py`, and a silence filter for short outputs. Findings on
synthetic speech: vocabulary hints cut errors far more than a bigger model
(small 11.9% → 3.0%; turbo 7.1% → 2.6% at 3.3× the latency), so small stays
the default (decision D2, provisional). Item 4 is closed without a "whisper
mode": accuracy did not change when audio was scaled down 300×. Still open:
re-run the benchmark on ~20 clips of David's own voice, and test real
whispered speech.

1. ASR model: benchmark `whisper-large-v3-turbo` (MLX, quantized) against
   small-q4 on your own speech: WER on 20 recorded clips, latency, RSS. Ship
   turbo if release-to-text stays under ~700 ms for a 10 s clip. Keep small as
   an option for low RAM.
2. Languages: setting with auto-detect or a fixed language (removes the
   hard-coded `language="en"`).
3. Vocabulary hints: feed dictionary words and recent context into whisper's
   `initial_prompt` (names, product terms like Supabase or Bedrock).
4. Whisper mode: input gain normalization (AGC) before ASR plus a lower RMS
   silence threshold, so soft speech transcribes.

## Phase 3: cleanup without an LLM (about 1 week)

**Status 2026-12-04: built and installed as 0.6.0.** Done: `pipeline.py`
stage runner, filler removal, spoken punctuation, numbered lists, dictionary
and snippets files with menu items, dictionary spellings fed to whisper as
hints. Agreed with David: cleanup runs only with Live typing off (preview in
the Flow Bar, cleaned text pasted on release); live-typed words stay raw.
Not done: "Add last correction…" menu item (the dictionary is edited as a
file). Needs David's hands-on test with Live typing off.

Deterministic, instant, always on (each rule can be toggled):

- Filler removal: um, uh, er, "you know", and similar (careful with
  legitimate "like").
- Spoken commands: "new line", "new paragraph", "comma", "period",
  "question mark", "open quote"… (on by default, toggleable).
- Personal dictionary: `wrong → right` replacements plus a word list for
  vocabulary hints. Menu item "Add last correction…".
- Snippets: say a trigger ("my calendar link") and get the expansion.
  Stored in `~/.config/codewithvoice/snippets.json`.
- Numbers and lists: "one … two … three …" spoken as items becomes a
  numbered list when the utterance clearly enumerates.

## Phase 4: AI auto-edit and Command Mode (about 2 weeks)

**Status 2026-12-05: built and installed as 0.7.0.** Decision D1: Claude Haiku
5.5 on Amazon Bedrock through David's own AWS profile (no API key; text goes
to his AWS account). Done: AI edit with rule-based fallback, per-app styles
(`styles` in config; no editing UI until Phase 6), Command Mode on Right
Option + Right Shift, both opt-in under an `AI` menu. Measured ~0.6 s per
edit. Needs David's hands-on test; the app itself has not been exercised
with a real dictation through AI edit or Command Mode.

LLM backend is a pluggable interface; the choice is decision D1 below.

1. Auto-edit: rewrite the cleaned transcript while preserving meaning. Handles
   self-corrections ("2… actually 3" → "3"), punctuation, paragraphs and
   lists. A strict prompt: no added content, never answer questions found in
   the text, and fall back to the rule-cleaned text on timeout (budget ~800 ms).
2. Styles per app: map the frontmost bundle id to a style.
   - Mail/Outlook: formal
   - Slack/Messages: casual, no trailing period
   - Notes/Docs: neutral
   - Terminal/VS Code/Cursor/Claude Code: verbatim, code-aware
   The map is editable in settings.
3. Command Mode: a second hotkey. Select text, hold the hotkey, speak an
   instruction ("make this shorter", "translate to Spanish", "turn into
   bullets"), and the selection is replaced. Reuses `selection.py` (⌘C with
   clipboard restore) and `inject.py`. Undo is the app's ⌘Z.
4. Privacy toggle: "AI edit off" per app, plus a global switch. With it off,
   nothing leaves the machine.

## Phase 5: modes and hotkeys (about 1 week)

**Status 2026-12-05: built and installed as 0.9.0.** Done: hands-free by
double-tap (tap to stop, Esc to cancel, 10-minute cap), ⌃⌥V paste-last,
configurable dictation key (Right Option/Command/Control, F13–F15), opt-in
volume ducking, Esc cancel (shipped earlier in 0.5.1). Not done: Fn/Globe as
a key (it does not reach the event tap), pausing media instead of lowering
the volume. Needs David's hands-on test of the double-tap timing.

- Hands-free: double-tap Right Option to start, tap again to stop. The
  overlay shows a timer.
- Esc while recording cancels (nothing is typed).
- "Paste last transcript" hotkey, for when the text went to the wrong field.
- Configurable PTT key (Right Option, Fn/Globe, Right Command, F-keys).
- Duck or pause media while recording (system volume or Now Playing pause),
  then restore.
- Keep the existing ⌃⌥S speak flow and the interview recording.

## Phase 6: history, settings, onboarding (about 2 weeks)

**Status 2026-12-05: built and installed as 0.8.0** (done before Phase 5 at
David's choice). Decision D3: WKWebView with a script-message bridge. Done:
settings window with eight tabs replacing most of the menu, local history
with search/copy/delete and retention, stats, per-app style editor, AI
connection test, permissions tab that opens by itself when a permission is
missing. Not done: re-paste from history into the previous app (copy only),
"fix and add to dictionary" from a history entry, a guided multi-step
onboarding (the Permissions tab stands in for it).

- History: SQLite at `~/.local/state/codewithvoice/history.db` with raw text,
  final text, app, timestamp, duration, and optional audio (off by default,
  with a retention setting). Searchable list with copy, re-paste, and "fix
  and add to dictionary".
- Settings window: native AppKit (PyObjC) or an in-process `WKWebView` with a
  JS↔Python bridge. No local HTTP server (AGENTS.md rule). Tabs: General,
  Hotkeys, Microphone, Dictionary, Snippets, Styles, AI, Privacy, About.
- Onboarding: a first-run window that walks through Microphone, Input
  Monitoring, and Accessibility, with live ✓ status for each and deep links
  into System Settings. It replaces the `tccutil` folklore in the docs.
- Stats: words dictated, time saved, WPM (local only).

## Phase 7: developer superpowers (about 1 week)

- Code-aware formatting in code apps: "camel case user id" → `userId`,
  "snake case" / "kebab case", spoken symbols ("dash dash force").
- File-name awareness: in Cursor, VS Code, or the terminal, gather the
  workspace file list (window title → project root; terminal cwd via AX) and
  feed the names as vocabulary hints. Optionally emit `@file` tags in Cursor.
- Claude Code integration: dictate straight into the prompt (already works);
  add a "voice reply" style tuned for prompts.

## Phase 8: distribution (ongoing)

**Status 2026-12-08.** Version 0.9.1 is published as the first GitHub release.
David decided against the paid Apple Developer Program, so releases are signed
with the local self-signed certificate and are not notarized. `install.sh`
installs the latest release with one Terminal command and no macOS warning; a
DMG downloaded in a browser still needs "Open Anyway". The build removes the
build machine's paths from the bundle and fails if any remain. Not built: an
in-app update check and the version in the menu.

The documentation was rewritten for 0.9.1 with one term per concept (see
`docs/reference/glossary.md`), a landing page, and new privacy, architecture,
and microphone-handling pages.

Developer ID signing and notarization (the seam exists in `build-app.sh`), an
in-app update check (Sparkle or a simple GitHub-releases check), and a version
display in the menu.

## Out of scope

Mobile apps, Windows/Linux, team-shared dictionaries and dashboards, a cloud
account.

## Decisions needed

- **D1: LLM backend for auto-edit and Command Mode.**
  - Claude Haiku via API: best quality, ~0.5–1 s, needs a key, and sends
    transcript text to Anthropic.
  - `claude -p`: no key handling, but 3–5 s of startup per call makes it too
    slow for every dictation.
  - Local small MLX model (~1–2 GB, e.g. a 1.5–3B instruct model at 4-bit):
    offline, weaker at self-corrections, more RAM on a machine already swapping.
  - Recommendation: build the interface with Haiku-API first and a local
    backend second; rule-based cleanup is always the fallback.
- **D2: ASR model.** Settle by the phase 2 benchmark.
- **D3: Settings UI technology.** Native AppKit vs WKWebView (faster to
  build, nicer UI).
- **D4: Default for live typing vs overlay preview** once AI edit exists.

## How each phase is verified

- Pure stages (cleanup, dictionary, snippets, styles, code formatting):
  pytest table tests, including the transcripts that bit us before.
- Pipeline and latency: `make smoke` grows a `--pipeline` mode that runs
  recorded clips end to end and prints per-stage timings.
- UI and hotkeys: the manual checklist in AGENTS.md, extended per phase.
- Reliability: `[warn]` count in the log over a week of real use.
