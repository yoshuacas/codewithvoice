# Shortcuts, menu, and settings

## Shortcuts

The dictation key is Right Option unless you change it under **Settings… → Dictation**.

| Shortcut | What it does |
|---|---|
| Hold the dictation key | Push-to-talk. Records while the key is down and types the text when you release it. There is no time limit |
| Tap the dictation key twice | Starts [hands-free mode](../guide/dictate-hands-free.md). Tap once more to finish. Stops after 10 minutes |
| **Right Shift** while holding the dictation key | [Command Mode](../guide/ai-edit.md#edit-selected-text-with-command-mode), when it is turned on. The recording becomes an instruction for the selected text |
| **Esc** during a recording | Cancels. Nothing more is typed. Words that Live typing has already typed stay |
| **⌃⌥V** | Pastes the last dictation again. After a restart it uses the newest entry in the history |
| **⌃⌥S** | Speaks the selected text. With nothing selected, speaks the last dictation |

The dictation key is also an ordinary modifier key, so CodeWithVoice separates dictation from other uses in two ways:

- If you press another key within 1 second of pressing the dictation key, CodeWithVoice treats the press as a keyboard shortcut such as Option+arrow, cancels the recording, and types nothing.
- CodeWithVoice discards a press that contains less than 0.3 seconds of audio and doesn't transcribe it.

## Menu bar icon

| Icon | Meaning |
|---|---|
| `⏳` | Loading the models at startup, or transcribing |
| `●` | Ready |
| `🟡` | Ready, but an AI feature is on and Claude can't be reached. Dictation uses text cleanup until the next request to Claude succeeds |
| `🔴` | Recording a dictation |
| `🎙` | Recording an interview |
| `✓` | Text was typed, or an interview was saved. Shown briefly |
| `∅` | The recording contained no speech. Shown briefly |
| `⚠` | An error. It stays after a microphone or model-loading failure until a later dictation succeeds. The `Status:` line gives the reason |

## Menu

| Item | What it does |
|---|---|
| `Status: …` | Shows `ready`, the progress of a model download or an interview, or the reason for the last error |
| **Start interview recording** / **Stop interview recording** | Starts or stops an [interview recording](../guide/record-interviews.md) |
| **Microphone** | Chooses the input device. **System default** follows the macOS setting. A chosen device that is unplugged is shown as `(not connected)`, and CodeWithVoice records from the system default until it returns |
| **Live typing** | Turns [Live typing](../guide/live-typing.md) on or off |
| **Mute summaries** | Silences spoken summaries. ⌃⌥S still works |
| **Settings…** | Opens the settings window |
| **History…** | Opens the settings window on the History tab |
| **Copy diagnostics** | Copies a report to the clipboard: version, permissions, dictation state, audio devices, and the last 150 lines of the log |
| **Quit** | Quits CodeWithVoice |

## Settings window

A change in the settings window applies immediately and is saved to the [configuration file](configuration.md).

### General

| Setting | What it does |
|---|---|
| Start at login | Opens CodeWithVoice when you log in. Shown in the installed app only |
| Flow Bar | Shows or hides the Flow Bar |
| Hide the Flow Bar from screen sharing | Keeps the Flow Bar out of screen shares, recordings, and screenshots. Takes effect after you reopen the app |
| Sounds | Plays a short sound when a recording starts and when it stops |
| Lower the volume while dictating | Turns the system volume down to a fifth during a recording and restores it afterward. If you change the volume yourself during the recording, your setting is kept |
| Voice | The voice for ⌃⌥S and spoken summaries. See [Change the speaking voice](../guide/change-voice.md) |
| Mute spoken summaries | The same setting as **Mute summaries** in the menu |

### Dictation

| Setting | What it does |
|---|---|
| Dictation key | Right Option, Right Command, Right Control, F13, F14, or F15 |
| Hands-free with a double-tap | Allows a double-tap of the dictation key to start hands-free mode |
| Microphone | The same setting as **Microphone** in the menu |
| Language | The language you dictate in, or **Auto-detect**. English by default |
| Speech model | Small, Large v3 Turbo compact, or Large v3 Turbo. See [Improve accuracy](../guide/improve-accuracy.md#3-try-a-larger-speech-model) |
| Live typing | The same setting as **Live typing** in the menu |

### Text cleanup

Three rules, each with its own switch: **Remove filler words**, **Spoken punctuation**, and **Numbered lists**. They apply when Live typing is off. See [Clean up dictated text](../guide/clean-up-dictation.md).

### Words

Three text boxes with a **Save** button each: the vocabulary, the dictionary, and snippets. [Configuration and files](configuration.md#word-files) describes the format of each.

### AI

| Setting | What it does |
|---|---|
| AI edit | Sends each dictation's text to Claude to be tidied before it is pasted. Needs Live typing off |
| Command Mode | Allows Right Shift during a recording to turn it into an instruction for the selected text |
| AWS profile, Region, Model | The AWS profile, Bedrock region, and model ID used for both features |
| Test connection | Sends a one-word request to Claude and reports whether it succeeded |
| Style per app | The style AI edit uses for each app: `neutral`, `formal`, `casual`, `code`, or `off` |

See [Use AI edit and Command Mode](../guide/ai-edit.md).

### History

Lists your past dictations, newest first, with the time, the app, the text that was typed, and what the speech model heard when the two differ. You can search, copy an entry, delete an entry, or delete everything. The four numbers at the top count dictations, words, minutes spoken, and words per minute.

| Setting | What it does |
|---|---|
| Keep history | Records each dictation. On by default |
| Delete entries after | Days to keep an entry. 30 by default |

### Permissions

Shows whether Microphone, Input Monitoring, and Accessibility are allowed, with a button that opens each pane in System Settings. The settings window opens on this tab at startup when a permission is missing.

### About

Shows the version, the status line, and the location of the log file. **Save clips for benchmarking** saves each dictation's audio and text to `~/Documents/codewithvoice-clips/`. It is off by default.

## Flow Bar

The Flow Bar appears at the bottom center of the screen that has keyboard focus while you dictate, and hides when the dictation is done. It doesn't take keyboard focus, and clicks pass through it to the window underneath. It appears on every Space and over full-screen apps.

| The Flow Bar shows | When |
|---|---|
| ![Bars and the words heard so far](../assets/flow-bar-listening.png){ width="440" } | Recording. The bars follow the microphone level, and the text is what the speech model hears so far. Long text keeps the newest words |
| ![Three dots and the word Polishing](../assets/flow-bar-polishing.png){ width="140" } | Transcribing. `Polishing` appears while AI edit is working |
| ![A check mark](../assets/flow-bar-done.png){ width="116" } | The text was typed |
| ![No speech detected](../assets/flow-bar-no-speech.png){ width="168" } | The recording was silent |
| ![A yellow Flow Bar](../assets/flow-bar-notice.png){ width="300" } | The text was typed with text cleanup because Claude couldn't be reached |
| ![A red Flow Bar](../assets/flow-bar-error.png){ width="166" } | An error, shown for 5 seconds. The `Status:` line in the menu keeps the reason |

Flat bars while you speak mean the wrong microphone is selected or the microphone is muted.

The speech model can revise the text in the Flow Bar between passes. The text that is typed comes from a final pass over the whole recording.

## Command line

| Command | What it does |
|---|---|
| `codewithvoice-speak "text"` | Sends text to the running app to read aloud. It also reads from standard input |
| `codewithvoice` | Starts the app in the foreground |

In the installed app, both commands are in `/Applications/CodeWithVoice.app/Contents/Resources/python/bin/`. From a source checkout, run them with `uv run`.

The Makefile targets for a source checkout:

```bash
make install   # create the virtual environment and install dependencies
make run       # run the app in the foreground
make test      # unit tests
make smoke     # load both models and run one transcription and one spoken sentence
make docs      # serve this site locally
make app       # build dist/CodeWithVoice.app
make dmg       # package the app as dist/CodeWithVoice-<version>.dmg
```
