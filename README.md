<h1 align="center">CodeWithVoice</h1>

<p align="center"><em>Dictation for developers that runs on your Mac.</em></p>

<p align="center">
  <a href="./LICENSE"><img src="https://img.shields.io/badge/license-MIT-blue" alt="MIT license" /></a>
  <img src="https://img.shields.io/badge/macOS-14%2B-lightgrey" alt="macOS 14 or later" />
  <img src="https://img.shields.io/badge/Apple%20Silicon-required-lightgrey" alt="Apple Silicon required" />
</p>

<p align="center">
  <a href="#install">Install</a> ·
  <a href="https://yoshuacas.github.io/codewithvoice/">Documentation</a> ·
  <a href="https://yoshuacas.github.io/codewithvoice/guide/">Guides</a> ·
  <a href="https://yoshuacas.github.io/codewithvoice/reference/glossary/">Glossary</a>
</p>

---

## What is CodeWithVoice?

CodeWithVoice is a macOS menu bar app for dictation. Hold Right Option, say what you want to write, and release. The text is typed where your cursor is: a Claude Code prompt, a terminal, an editor, an email.

The speech model is OpenAI's Whisper, and it runs on your Mac through Apple's MLX framework. No audio is sent anywhere. Two optional features, AI edit and Command Mode, send the text of a dictation to Claude Haiku on Amazon Bedrock through your own AWS account. Both are off when you install.

## Features

- **Push-to-talk and hands-free mode.** Hold the dictation key (Right Option by default) to dictate, or tap it twice to dictate without holding it. Esc cancels.
- **Flow Bar.** A small bar at the bottom of the screen shows the microphone level and the words heard so far.
- **Text cleanup.** Three rules remove filler words, turn "comma" and "new line" into the symbol, and format spoken lists.
- **Vocabulary, dictionary, snippets.** In a test of 24 sentences full of product names, adding the names to the vocabulary cut the word error rate from 11.9% to 3.0%.
- **AI edit.** Claude removes false starts and applies corrections you make mid-sentence, in about 0.6 seconds, with a tone set for each app.
- **Command Mode.** Select text, hold the dictation key, press Right Shift, and say "make this shorter".
- **Spoken summaries.** A Claude Code hook reads a one-sentence summary of each reply aloud. ⌃⌥S reads any selected text.
- **History.** Dictations are kept on your Mac for 30 days, with search.

## Install

You need a Mac with Apple Silicon and macOS 14 or later. Open Terminal and run:

```bash
curl -fsSL https://raw.githubusercontent.com/yoshuacas/codewithvoice/main/install.sh | sh
```

[install.sh](./install.sh) downloads the latest release (about 550 MB), checks it against the checksum published with the release, copies **CodeWithVoice** to Applications, and opens it. It doesn't ask for a password. Run the same command again to update.

Then:

1. Wait for the menu bar icon to change from `⏳` to `●`. The first launch downloads about 500 MB of models.
2. Allow Microphone, Input Monitoring, and Accessibility on the Permissions tab that opens, then quit and reopen the app.
3. Click in a text field, hold **Right Option**, wait half a second, speak, and release.

The [tutorial](https://yoshuacas.github.io/codewithvoice/tutorials/getting-started/) covers each step in detail.

### Install from the DMG

You can also download `CodeWithVoice-<version>.dmg` from [Releases](https://github.com/yoshuacas/codewithvoice/releases) and drag **CodeWithVoice** to Applications. Releases aren't notarized, so macOS blocks the first launch of an app downloaded in a browser. On macOS 15, open **System Settings → Privacy & Security** and click **Open Anyway**. On macOS 14, right-click the app and choose **Open**.

## Build from source

You need [Homebrew](https://brew.sh) and [uv](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/yoshuacas/codewithvoice.git
cd codewithvoice
make install   # create the virtual environment
make espeak    # install espeak-ng for the speaking voice
make run       # run from the terminal
make app       # or build dist/CodeWithVoice.app
```

When you run from a terminal, macOS assigns the three permissions to the terminal app.

## Use it with Claude Code

Dictate your prompt into the Claude Code input the same way as into any app. To hear a summary of each reply, add the Stop hook:

```bash
mkdir -p ~/.claude/hooks
curl -fsSL -o ~/.claude/hooks/speak-summary.py \
  https://raw.githubusercontent.com/yoshuacas/codewithvoice/main/hooks/speak-summary.py
```

Then register it in `~/.claude/settings.json`, as shown in [Dictate to Claude Code and hear its replies](https://yoshuacas.github.io/codewithvoice/guide/claude-code-voice/).

## Documentation

- [Install and dictate](https://yoshuacas.github.io/codewithvoice/tutorials/getting-started/): the tutorial
- [Guides](https://yoshuacas.github.io/codewithvoice/guide/): hands-free mode, text cleanup, AI edit, Claude Code, troubleshooting
- [Reference](https://yoshuacas.github.io/codewithvoice/reference/): shortcuts, settings, configuration, files
- [Glossary](https://yoshuacas.github.io/codewithvoice/reference/glossary/): each term, with the Wispr Flow name for the same feature
- [How it works](https://yoshuacas.github.io/codewithvoice/explanation/architecture/): architecture, microphone handling, privacy

The site is built from [`docs/`](./docs) with MkDocs Material. `make docs` serves it locally.

## Limits

- macOS on Apple Silicon only.
- Text cleanup, the dictionary, snippets, and AI edit apply when Live typing is off.
- Words spoken in the first half second after you press the dictation key aren't captured.
- AI edit and Command Mode need an AWS account with access to Claude Haiku on Amazon Bedrock.

## Contributing

[CONTRIBUTING.md](./CONTRIBUTING.md) has the setup and test commands. AI coding agents should read [AGENTS.md](./AGENTS.md) first. To report a security problem, see [SECURITY.md](./SECURITY.md).

## License

[MIT](./LICENSE). The Whisper weights are MIT licensed and Kokoro is Apache 2.0.
