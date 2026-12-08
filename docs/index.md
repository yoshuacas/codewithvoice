---
title: Dictation for developers that runs on your Mac
description: Dictation for developers that runs on your Mac.
hide:
  - navigation
  - toc
---

<div class="cwv-home" markdown>

<div class="cwv-hero" markdown>

# CodeWithVoice

<p class="cwv-tagline">Dictation for developers that runs on your Mac.</p>

<p class="cwv-lead">Hold a key, say what you want to write, and release. CodeWithVoice types it where your cursor is: a Claude Code prompt, a terminal, an editor, an email. The speech model runs on your Mac, so your audio stays there.</p>

<div class="cwv-actions" markdown>
[Install and dictate](tutorials/getting-started.md){ .md-button .md-button--primary }
[View on GitHub](https://github.com/yoshuacas/codewithvoice){ .md-button }
</div>

</div>

<div class="cwv-demo" aria-hidden="true">
  <div class="cwv-pill">
    <span class="cwv-bars"><i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i></span>
    <span>so let's meet at two, actually make that three tomorrow</span>
  </div>
</div>
<p class="cwv-caption">The Flow Bar shows the microphone level and the words CodeWithVoice hears while you speak.</p>

## What it does

<div class="grid cards" markdown>

-   **Push-to-talk dictation**

    Hold Right Option and speak. When you release the key, the text is typed into the app that has keyboard focus. You can choose a different dictation key.

-   **Hands-free mode**

    Tap the dictation key twice to start and once to finish. Use it for a long prompt or message.

-   **Text cleanup**

    CodeWithVoice removes "um" and "uh", turns "comma" and "new line" into the symbol, and formats "one, two, three" as a numbered list.

-   **AI edit**

    Claude removes false starts and applies the corrections you make mid-sentence. "Meet at two, actually make that three" is typed as "Meet at three." AI edit is optional and uses your own AWS account.

-   **Command Mode**

    Select text, hold the dictation key, press Right Shift, and say "make this shorter" or "translate to Spanish". The result replaces the selection.

-   **Vocabulary, dictionary, snippets**

    List the names and terms you use so the speech model spells them correctly, add your own corrections, and expand a short phrase into longer text.

-   **Spoken summaries**

    When Claude Code finishes a turn, CodeWithVoice reads a one-sentence summary aloud. Press ⌃⌥S to hear any selected text.

-   **History**

    Every dictation is kept on your Mac for 30 days. You can search it, copy from it, delete entries, or turn it off.

</div>

## Speech stays on your Mac

The speech model is OpenAI's Whisper, running through Apple's MLX framework. The voice that reads text aloud is Kokoro. Both run on your Mac after a one-time download of about 500 MB, and no audio is sent anywhere.

AI edit and Command Mode are off when you install. If you turn them on, CodeWithVoice sends the text of your dictation to Claude Haiku on Amazon Bedrock through an AWS profile you choose. [Privacy](explanation/privacy.md) lists everything the app stores and sends.

## Made for coding tools

CodeWithVoice types into whatever has keyboard focus, so it works as voice input for Claude Code, Cursor, and any terminal or editor. Three features exist for that use:

- The **vocabulary** gives the speech model words like `kubectl` and `Supabase` as hints. In a test of 24 spoken sentences full of product names, the word error rate fell from 11.9% to 3.0% with those names in the vocabulary.
- The **code** style tells AI edit to keep commands and technical terms as you said them when you dictate into a terminal or editor.
- A **Claude Code hook** speaks a one-sentence summary of each reply when Claude finishes a turn.

[Dictate to Claude Code and hear its replies](guide/claude-code-voice.md) walks through the setup.

## The settings window

![The Dictation tab of the settings window, with the dictation key, hands-free mode, microphone, language, speech model, and Live typing](assets/settings-dictation.png){ .cwv-shot }

Every setting applies as soon as you change it. The window has tabs for dictation, text cleanup, your words, AI, history, and permissions.

## What you need

| | |
|---|---|
| Mac | Apple Silicon (M1 or later) |
| macOS | 14 Sonoma or later |
| Disk | 1.2 GB for the app, plus about 500 MB for the models |
| For AI edit and Command Mode | An AWS account with access to Claude Haiku on Amazon Bedrock |

## What it doesn't do yet

- There is no Windows, Linux, or mobile version.
- Releases aren't notarized by Apple. The [install command](tutorials/getting-started.md#1-install-the-app) avoids the macOS warning. A DMG downloaded in a browser needs one extra step in System Settings.
- Text cleanup, the dictionary, snippets, and AI edit apply when Live typing is off. With Live typing on, words are typed as you speak, exactly as heard.
- The microphone takes about half a second to start, so words spoken in that half second aren't captured.

## Coming from Wispr Flow?

CodeWithVoice uses the same names for the features that work the same way: Flow Bar, push-to-talk, hands-free mode, Command Mode, dictionary, snippets, and history. The [glossary](reference/glossary.md) lists each term next to the one Wispr Flow uses and notes where the behavior differs.

## Start here

<div class="grid cards" markdown>

-   **[Install and dictate](tutorials/getting-started.md)**

    Install the app and dictate your first sentence. About 10 minutes, most of it the model download.

-   **[Guides](guide/index.md)**

    Hands-free mode, text cleanup, AI edit, Claude Code, and fixes for common problems.

-   **[Reference](reference/index.md)**

    Every shortcut, menu item, setting, and file.

-   **[How it works](explanation/architecture.md)**

    Why the app is one process, and how text appears while you are still speaking.

</div>

</div>
