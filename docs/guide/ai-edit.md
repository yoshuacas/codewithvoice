# How to use AI edit and Command Mode

**Goal:** have Claude polish what you dictate, in a tone that fits the app you
are typing into, and edit selected text by voice.

Both features send text to Claude Haiku on **Amazon Bedrock, through your own
AWS account**. Both are off until you turn them on. With them off, nothing you
dictate leaves your Mac.

## Before you start

You need an AWS profile that can call Bedrock, and the model
`us.anthropic.claude-haiku-5-5` enabled in that account.

1. Open `~/.config/codewithvoice/config.json` (quit the app first; it
   rewrites this file when a menu setting changes).
2. Set the profile and region:

    ```json
    "ai_aws_profile": "bedrock",
    "ai_aws_region": "us-east-1"
    ```

3. Start the app again.

Leave `ai_aws_profile` as `null` to use your default AWS credentials.

## Turn on AI edit

1. Turn **Live typing** off. AI edit rewrites the whole sentence, so it works
   on the text pasted at release, the same as [text cleanup](clean-up-dictation.md).
2. Choose **AI → AI edit** in the menu.
3. Dictate. The Flow Bar shows your words, then `Polishing`, then `✓`.

What it changes:

| You say | You get |
|---|---|
| "um so let's meet at 2 actually make that 3 tomorrow" | "Let's meet at 3 tomorrow." |
| "hey Priya comma can you review the pull request question mark" | "Hey Priya, can you review the pull request?" |
| "my priorities are one ship the overlay two fix the mic" | a numbered list |

It removes fillers and false starts, applies corrections you make mid-sentence,
fixes punctuation, and uses the spellings from your
[vocabulary](improve-accuracy.md) and dictionary. It is told never to answer a
question you dictate or to add content, and an answer that is much longer than
what you said is thrown away.

An edit takes about 0.6 seconds. The first one after a few idle minutes takes
longer, so the app prepares the connection when you press the key.

## When Claude cannot be reached

If Claude does not answer within 4 seconds (no network, expired AWS login),
the [rule-based cleanup](clean-up-dictation.md) is used instead, so you never
lose the dictation. The app shows that it is running in this reduced way:

- The Flow Bar pill turns **yellow**: `✓ Typed with basic cleanup (AI unavailable)`.
- The menu bar dot turns **yellow** (`🟡`) and stays yellow while idle.
- The `Status:` menu item gives the reason, for example
  `AI unavailable, using basic cleanup — timed out after 4s`.

The check also runs when you press the key and when you turn an AI feature
on, so the dot can turn yellow before you finish speaking. It goes back to `●`
after the next AI call that succeeds. A common cause is an expired AWS login;
renew it and dictate again.

## Styles per app

AI edit adjusts tone to the app that has keyboard focus:

| Style | Apps by default | Effect |
|---|---|---|
| `formal` | Mail, Outlook | Complete sentences, standard punctuation |
| `casual` | Slack, Messages, WhatsApp, Discord, Teams | Relaxed; a single short sentence gets no final period |
| `code` | Terminal, iTerm2, Warp, Ghostty, VS Code, Cursor, Xcode, IntelliJ, PyCharm | Changes as little as possible; keeps commands and technical terms |
| `neutral` | everything else | Plain cleanup in your own words |

To change the style for an app, or to keep AI edit away from it, add its
bundle identifier to `styles` in the config file:

```json
"styles": {
  "com.apple.Notes": "off",
  "com.apple.mail": "casual"
}
```

`off` means text typed into that app is never sent to Claude; it gets the
rule-based cleanup. To find an app's bundle identifier, run
`osascript -e 'id of app "Notes"'`.

## Command Mode: edit selected text by voice

1. Choose **AI → Command Mode (Right Option + Right Shift)** in the menu.
2. Select some text in any app.
3. Hold **Right Option**, press **Right Shift** right away, and say what to do:
   "make this shorter", "translate to Spanish", "turn this into bullet points".
   The Flow Bar shows `✎` while it listens.
4. Release. The selection is replaced with the result. Undo with ⌘Z.

Press Right Shift before you start speaking. Once Live typing has typed words
into the app, the recording stays a normal dictation.

If nothing is selected, the Flow Bar says `Select text first`. Command Mode
sends the selected text and your instruction to Claude; it works with Live
typing on or off, and does not need AI edit to be on.
