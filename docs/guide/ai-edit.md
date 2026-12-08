# Use AI edit and Command Mode

AI edit has Claude tidy what you dictate before it is pasted. Command Mode edits selected text by voice.

Both features send text to Claude Haiku on Amazon Bedrock, through your own AWS account. Both are off until you turn them on. While they are off, nothing you dictate leaves your Mac.

## Before you start

You need an AWS profile that can call Amazon Bedrock, with the model `us.anthropic.claude-haiku-5-5` enabled in that account.

1. Open **Settings… → AI**.
2. Under **Connection**, enter your **AWS profile** and **Region**. Leave the profile empty to use your default AWS credentials.
3. Click **Test connection**. "Claude answered. The connection works." confirms that the profile, region, and model are right. Any other result shows the error from AWS.

## Turn on AI edit

1. Open **Settings… → Dictation** and turn **Live typing** off. AI edit works on the complete text, which CodeWithVoice has only when it pastes on release.
2. Open **Settings… → AI** and turn on **AI edit**.
3. Dictate. The Flow Bar shows your words, then `Polishing`, then `✓`.

| You say | CodeWithVoice types |
|---|---|
| "um so let's meet at 2 actually make that 3 tomorrow" | "Let's meet at 3 tomorrow." |
| "hey Priya comma can you review the pull request question mark" | "Hey Priya, can you review the pull request?" |
| "run cube control get pods and uh check the logs" | "run kubectl get pods and check the logs" |

AI edit removes filler words and false starts, applies corrections you make mid-sentence, fixes punctuation, and uses the spellings in your vocabulary and dictionary. CodeWithVoice tells Claude to treat your words as text to type. In our tests it typed "What is the capital of France?" as a question and didn't answer it. As a second check, CodeWithVoice discards any result that is more than about a third longer than what you said and uses text cleanup for that dictation.

An edit takes about 0.6 seconds. The first edit after a few idle minutes takes 4 to 5 seconds, because AWS credentials have to be fetched. CodeWithVoice starts that work when you press the dictation key, so it is usually finished by the time you release it.

## When Claude can't be reached

If Claude doesn't answer within 4 seconds, CodeWithVoice uses [text cleanup](clean-up-dictation.md) for that dictation and tells you in three places:

- The Flow Bar turns yellow and reads `✓ Typed with basic cleanup (AI unavailable)`.
- The menu bar icon changes to `🟡` while the app is idle.
- The `Status:` line in the menu gives the reason, such as `AI unavailable, using basic cleanup — timed out after 4s`.

CodeWithVoice also checks the connection when you press the dictation key and when you turn an AI feature on, so the menu bar icon can turn yellow before you finish speaking. It returns to `●` after the next request that succeeds. If your AWS login has expired, renew it and dictate again.

## Set the style for each app

AI edit matches its tone to the app that has keyboard focus.

| Style | Apps that use it by default | What it does |
|---|---|---|
| `formal` | Mail, Outlook | Complete sentences and standard punctuation |
| `casual` | Slack, Messages, WhatsApp, Discord, Teams | A relaxed tone. A single short sentence gets no final period |
| `code` | Terminal, iTerm2, Warp, Ghostty, VS Code, Cursor, Xcode, IntelliJ, PyCharm | Changes as little as possible and keeps commands and technical terms |
| `neutral` | Every other app | Cleans up the text in your own words |
| `off` | None | Text typed into this app is never sent to Claude. It gets text cleanup |

To change an app's style, open **Settings… → AI** and use the **Style per app** table. To add an app that isn't listed, enter its bundle identifier and click **Add**. This command prints an app's bundle identifier:

```bash
osascript -e 'id of app "Notes"'
```

## Edit selected text with Command Mode

1. Open **Settings… → AI** and turn on **Command Mode**.
2. Select some text in any app.
3. Hold the dictation key, press **Right Shift** before you start speaking, and say what to do: "make this shorter", "translate to Spanish", "turn this into bullet points". The Flow Bar shows `✎` while it listens.
4. Release the dictation key. The result replaces the selection. Press ⌘Z to undo.

If nothing is selected, the Flow Bar reads `Select text first`.

Command Mode sends the selected text and your instruction to Claude. It works with Live typing on or off, and AI edit doesn't have to be on. If Live typing has already typed words into the app before you press Right Shift, the recording stays an ordinary dictation.
