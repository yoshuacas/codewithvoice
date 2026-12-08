# Privacy

CodeWithVoice keeps some data on your Mac and sends some over the network. You can turn each of those off.

## What never leaves your Mac

No feature sends recorded audio anywhere. The speech model runs on your Mac, and CodeWithVoice has no server of its own.

With the default settings, the text of your dictations also stays on your Mac.

## What CodeWithVoice sends, and when

| What | Where it goes | When |
|---|---|---|
| A request for model files | Hugging Face | The first launch, and the first time you choose a different speech model. The request names the model and contains nothing from your dictations |
| The text of a dictation, the style for the current app, and up to 60 terms from your vocabulary and dictionary | Claude Haiku on Amazon Bedrock, in your AWS account | Each dictation, when **AI edit** is on and the app's style isn't `off` |
| The text you selected and your spoken instruction, as text | Claude Haiku on Amazon Bedrock, in your AWS account | Each time you use **Command Mode** |
| A one-word test request | Claude Haiku on Amazon Bedrock, in your AWS account | When you turn an AI feature on, and each time you press the dictation key while one is on. The request prepares the connection |
| The text of a Claude Code reply | Claude, through the `claude` command and your Claude Code account | After each Claude Code turn, if you installed the [spoken summaries hook](../guide/claude-code-voice.md). The hook is a separate script that you add yourself |

AI edit and Command Mode are off when you install CodeWithVoice. CodeWithVoice makes requests to Amazon Bedrock with your AWS credentials. Your AWS account bills and governs them. CodeWithVoice makes no other network requests: it has no account system, analytics, or update check.

To keep one app's text away from Claude while AI edit is on, set that app's style to `off` under **Settings… → AI**.

## What CodeWithVoice stores

| What | Where | How to turn it off or remove it |
|---|---|---|
| History: the text of each dictation, what the speech model heard, the app, the time, and the length. Kept for 30 days by default | `~/.local/state/codewithvoice/history.db` | Turn off **Keep history**, or click **Delete all**, under **Settings… → History** |
| Settings, vocabulary, dictionary, and snippets | `~/.config/codewithvoice/` | Delete the folder |
| A log of timings, device changes, and errors. It never contains dictated text | `~/Library/Logs/CodeWithVoice.log` | Delete the file |
| Interview transcripts and audio | `~/Documents/codewithvoice-interviews/` | Created only when you record an interview. Delete the files |
| Audio and text of each dictation | `~/Documents/codewithvoice-clips/` | Off by default. Created only while **Save clips for benchmarking** is on |

Dictation audio is held in memory while it is transcribed and is then discarded, unless **Save clips for benchmarking** is on.

**Copy diagnostics** puts the app version, permission states, device names, your settings, and the end of the log on the clipboard. It doesn't include history or dictated text. Read the report before you paste it somewhere public, because it includes the names of your audio devices and your AWS profile name.

## The microphone

CodeWithVoice opens the microphone when you press the dictation key or start an interview recording, and closes it when the recording ends. macOS shows its orange microphone indicator while it is open.

Hands-free mode is the one dictation that records with no key held. It shows the Flow Bar and the `🔴` menu bar icon the whole time, and it stops after 10 minutes.

The macOS audio system has at times failed to close the microphone. When that happens, CodeWithVoice restarts itself to release it.

## The Flow Bar and screen sharing

The Flow Bar shows the words you are dictating. By default it is excluded from screen sharing, screen recording, and screenshots, so people watching your screen don't see it. **Settings… → General → Hide the Flow Bar from screen sharing** controls this.
