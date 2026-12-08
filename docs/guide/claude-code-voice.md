# Dictate to Claude Code and hear its replies

You dictate prompts into Claude Code, and CodeWithVoice reads a one-sentence summary of each reply aloud.

## Dictate your prompts

Click in the Claude Code prompt, hold the dictation key, speak, and release. CodeWithVoice types into whichever app has keyboard focus, so this works in any terminal and in the Claude Code panel of an editor.

Three settings help with prompts:

- **Vocabulary.** Add the names of your services, libraries, and teammates under **Settings… → Words**, so the speech model spells them correctly. See [Improve accuracy](improve-accuracy.md).
- **Hands-free mode.** Tap the dictation key twice to dictate a long prompt without holding the key. See [Dictate hands-free](dictate-hands-free.md).
- **The `code` style.** If you use [AI edit](ai-edit.md), it applies the `code` style in Terminal, iTerm2, Warp, Ghostty, VS Code, and Cursor. That style removes filler words and keeps commands and technical terms as you said them.

## Hear a summary of each reply

Claude Code can run a command when it finishes a turn. This is called a Stop hook. CodeWithVoice provides one that summarizes the reply in one sentence and hands it to the app to read aloud.

You need CodeWithVoice running, and the `claude` command on your `PATH`.

1. Copy the hook to your Claude Code folder:

    ```bash
    mkdir -p ~/.claude/hooks
    curl -fsSL -o ~/.claude/hooks/speak-summary.py \
      https://raw.githubusercontent.com/yoshuacas/codewithvoice/main/hooks/speak-summary.py
    ```

    From a source checkout, run `cp hooks/speak-summary.py ~/.claude/hooks/` to copy the same file.

2. Register it in `~/.claude/settings.json`. Create the file if it doesn't exist. If the file already has a `hooks` section, add the `Stop` entry to it.

    ```json
    {
      "hooks": {
        "Stop": [
          {
            "hooks": [
              {
                "type": "command",
                "command": "python3 ~/.claude/hooks/speak-summary.py",
                "async": true,
                "timeout": 60
              }
            ]
          }
        ]
      }
    }
    ```

3. Start a new Claude Code session. Claude Code reads hooks when a session starts.
4. Ask Claude something. When it finishes, you hear a one-sentence summary.

`"async": true` runs the hook in the background, so you can type your next prompt while the summary is prepared.

To silence the summaries, click the menu bar icon and choose **Mute summaries**. ⌃⌥S still reads selected text.

### What the hook does

1. Claude Code runs `speak-summary.py` when a turn ends and passes it the path of the conversation transcript.
2. The hook reads the last reply and asks Claude for a one-sentence summary with `claude -p --model haiku`. The reply text goes through your Claude Code account, the same as the conversation itself.
3. The hook writes the sentence to a file in `~/.local/state/codewithvoice/speak/`.
4. CodeWithVoice checks that folder every half second and reads the sentence aloud.

If the summary request fails, the hook uses the first two sentences of the reply. The hook uses only the Python standard library, so one copy works for every project.

### Use it in one project only

Put the same `Stop` entry in the project's `.claude/settings.json` and point the command at a copy of the hook inside the project:

```json
"command": "python3 \"$CLAUDE_PROJECT_DIR\"/hooks/speak-summary.py"
```

### Change the summary

Edit your copy of `speak-summary.py`:

- `PROMPT` sets the length and style. The default asks for one sentence under 25 words.
- `SUMMARY_MODEL` sets the model. The default is `haiku`.

The voice is the one chosen under **Settings… → General → Voice**.

## Speak any text from the shell

`codewithvoice-speak` sends text to the running app to read aloud:

```bash
codewithvoice-speak "build finished"
make test 2>&1 | tail -1 | codewithvoice-speak
```

In the installed app the command is at `/Applications/CodeWithVoice.app/Contents/Resources/python/bin/codewithvoice-speak`. From a source checkout, run it with `uv run codewithvoice-speak`.

Before speaking, CodeWithVoice removes Markdown formatting and replaces code blocks with the words "code omitted".

## If you hear nothing

1. Check that the menu bar icon is `●`. CodeWithVoice reads the folder only after its models have loaded.
2. Check that **Mute summaries** is off in the menu.
3. Run `codewithvoice-speak "test"`. If you hear it, the app is working and the hook isn't registered or not running.
4. Start a new Claude Code session. Hooks added during a session aren't loaded.
5. CodeWithVoice discards a summary older than 30 seconds, so that it doesn't read out every summary written while it was closed.

## If the summary describes the previous reply

Copies of the hook downloaded before December 7, 2026 read Claude Code's transcript before the newest reply had been written to it. Download the hook again with the `curl` command in step 1.
