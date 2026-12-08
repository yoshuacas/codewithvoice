# Configuration and files

## Configuration file

CodeWithVoice saves its settings in `~/.config/codewithvoice/config.json`. The settings window writes this file, so you rarely need to edit it. If you do, quit the app first, because the app rewrites the file whenever a setting changes.

A key that is missing from the file takes its default.

| Key | Type | Default | Meaning |
|---|---|---|---|
| `ptt_key` | string | `"alt_r"` | Dictation key: `alt_r`, `cmd_r`, `ctrl_r`, `f13`, `f14`, or `f15` |
| `hands_free` | bool | `true` | A double-tap of the dictation key starts hands-free mode |
| `input_device` | string or `null` | `null` | Microphone name. `null` follows the macOS default input |
| `language` | string | `"en"` | Language code for the speech model, or `"auto"` |
| `asr_model` | string | `"mlx-community/whisper-small-mlx-q4"` | Hugging Face repository of the speech model |
| `live_typing` | bool | `true` | Type words while you speak |
| `remove_fillers` | bool | `true` | Text cleanup: remove "um", "uh", "er", and a parenthetical "you know" |
| `spoken_punctuation` | bool | `true` | Text cleanup: turn "comma", "new line", and similar commands into the symbol |
| `format_lists` | bool | `true` | Text cleanup: turn "One, … Two, …" into a numbered list |
| `ai_edit` | bool | `false` | Send each dictation's text to Claude to be tidied |
| `command_mode` | bool | `false` | Right Shift during a recording edits the selected text |
| `ai_aws_profile` | string or `null` | `null` | AWS profile used to call Amazon Bedrock. `null` uses the default credentials |
| `ai_aws_region` | string | `"us-east-1"` | Bedrock region |
| `ai_model` | string | `"us.anthropic.claude-haiku-5-5"` | Bedrock model ID |
| `styles` | object | `{}` | Your changes to the style per app: bundle identifier to `neutral`, `formal`, `casual`, `code`, or `off` |
| `overlay` | bool | `true` | Show the Flow Bar |
| `overlay_hidden_from_capture` | bool | `true` | Keep the Flow Bar out of screen capture. Read when the app starts |
| `sounds` | bool | `false` | Play a sound when a recording starts and stops |
| `duck_audio` | bool | `false` | Lower the system volume during a recording |
| `voice` | string | `"af_heart"` | Speaking voice |
| `mute_summaries` | bool | `false` | Don't read spoken summaries aloud |
| `history` | bool | `true` | Keep a history of dictations |
| `history_days` | int | `30` | Delete history entries older than this many days |
| `save_clips` | bool | `false` | Save each dictation's audio and text for benchmarking |

## Word files

The vocabulary, the dictionary, and snippets are plain text files in `~/.config/codewithvoice/`. The **Words** tab of the settings window edits them, and you can also edit them in any text editor. CodeWithVoice reads a file again whenever it changes. Lines that start with `#` are comments.

| File | Format | Example |
|---|---|---|
| `vocabulary.txt` | One name or term per line | `Supabase` |
| `dictionary.txt` | `what it hears -> what you want` | `super base -> Supabase` |
| `snippets.txt` | `trigger phrase -> text to type`, with `\n` for a line break | `email sign off -> Best regards,\nYour Name` |

CodeWithVoice gives the vocabulary to the speech model before each pass. The model uses about the first 600 characters.

Dictionary entries and snippets match whole words, ignore capitalization, and allow punctuation between the words of a phrase, so `super base` also matches "Super-base". When two phrases overlap, the longer one is applied first. Both apply only when Live typing is off.

## Where files are kept

| Path | Contents |
|---|---|
| `~/.config/codewithvoice/config.json` | Settings |
| `~/.config/codewithvoice/vocabulary.txt`, `dictionary.txt`, `snippets.txt` | Word files |
| `~/.local/state/codewithvoice/history.db` | History of dictations, a SQLite database |
| `~/.local/state/codewithvoice/speak/` | Text waiting to be read aloud |
| `~/Library/Logs/CodeWithVoice.log` | Log of the installed app |
| `~/Documents/codewithvoice-interviews/` | Interview transcripts and audio |
| `~/Documents/codewithvoice-clips/` | Benchmark clips, when **Save clips for benchmarking** is on |
| `~/.cache/huggingface/hub/` | Downloaded models |

To remove CodeWithVoice completely, delete the app and these paths. The last one is shared with other tools that use Hugging Face models. Inside it, CodeWithVoice's models are the folders that start with `models--mlx-community--whisper` and `models--hexgrad--Kokoro`.

## Models

| Purpose | Model | Download |
|---|---|---|
| Speech model, default | `mlx-community/whisper-small-mlx-q4` | about 200 MB |
| Speech model, optional | `mlx-community/whisper-large-v3-turbo-q4` | about 470 MB |
| Speech model, optional | `mlx-community/whisper-large-v3-turbo` | about 1.6 GB |
| Speaking voice | `hexgrad/Kokoro-82M` | about 300 MB |

CodeWithVoice downloads the default speech model and the speaking voice from Hugging Face on first launch, and an optional speech model the first time you choose it.

## History

When **Keep history** is on, each dictation adds a row to `history.db` with the time, the app that had keyboard focus, the text that was typed, what the speech model heard, and the length of the recording. Rows older than `history_days` are deleted when a new one is added. Command Mode results are recorded too, with your instruction in place of the heard text.

## Log

The installed app writes its log to `~/Library/Logs/CodeWithVoice.log`. When the file passes 5 MB, the app renames it to `CodeWithVoice.log.old` and starts a new one. From a source checkout, the log goes to the terminal.

Each line starts with the date and time. The log records timings, device changes, and errors. It never contains the text you dictated.

| Line starts with | Meaning |
|---|---|
| `[load]` | Models loaded, or a speech model was switched |
| `[asr]` | One transcription pass: seconds of audio, seconds of computing, and their ratio |
| `[ptt]` | Dictation key events, such as a discarded recording |
| `[devices]` | An audio device was added or removed, or the microphone was changed |
| `[ai]` | An AI edit or Command Mode request: how long it took, or why it failed |
| `[warn]` | An error that was also shown as a notification |
| `[health]` | The app found a recording that couldn't finish and restarted itself |

Lines that begin with `||PaMacCore` come from the audio library and have no date.

## Speak folder

Any program can ask CodeWithVoice to speak by writing a UTF-8 `.txt` file into `~/.local/state/codewithvoice/speak/`. Write the file under a name that starts with a dot and rename it when it is complete, so that CodeWithVoice never reads half a file. `codewithvoice-speak` does this for you.

CodeWithVoice checks the folder every half second once its models are loaded. It discards a file that is more than 30 seconds old.
