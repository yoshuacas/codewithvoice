# Glossary

CodeWithVoice uses each of these terms with one meaning, in the app and in this documentation.

If you have used Wispr Flow, the third column gives its name for the same thing. Where the feature works the same way, CodeWithVoice uses the same name. The Wispr Flow terms come from its public website and documentation as of December 2026.

| Term | What it means in CodeWithVoice | In Wispr Flow |
|---|---|---|
| **AI edit** | An optional step in which Claude tidies a dictation before it is pasted: it removes false starts, applies corrections you make mid-sentence, and matches the tone to the app. It runs in your AWS account | Smart Formatting and Backtrack, under the setting "Apply AI formatting" |
| **Cancel** | Pressing Esc during a recording. The recording is discarded and nothing is typed | Cancel |
| **Command Mode** | Editing selected text by voice: hold the dictation key, press Right Shift, and say an instruction | Command Mode. Flow's version can also draft new text and search the web |
| **Dictation** | One recording and the text it produces | Dictation |
| **Dictation key** | The key that starts a dictation. Right Option by default | The push-to-talk shortcut |
| **Dictionary** | Your corrections, written as `what it hears -> what you want`. Applied when Live typing is off | Dictionary |
| **Flow Bar** | The small bar at the bottom of the screen that shows the microphone level, the words heard so far, and the result. In CodeWithVoice it has no buttons, and clicks pass through it | Flow Bar |
| **Hands-free mode** | A dictation started with two taps of the dictation key and ended with one. It stops after 10 minutes | Hands-free mode. Flow's stops after 20 minutes |
| **History** | The list of your past dictations, kept on your Mac | History |
| **Interview recording** | A long recording saved as a transcript file and an audio file. It types nothing into other apps | Notetaker is the nearest. Interview recording doesn't write summaries |
| **Live typing** | A setting. On: words are typed while you speak, exactly as heard. Off: words appear in the Flow Bar and the finished text is pasted when you release the dictation key | No equivalent. Flow always pastes when you finish |
| **Menu bar icon** | The CodeWithVoice symbol in the menu bar. It changes to show what the app is doing | Menu bar icon |
| **Paste last dictation** | ⌃⌥V, which pastes your most recent dictation again | Paste last transcript |
| **Permissions** | Microphone, Input Monitoring, and Accessibility, which macOS must allow before dictation works | Permissions |
| **Push-to-talk** | Dictating by holding the dictation key and releasing it when you finish | Push to talk |
| **Settings window** | The window opened by **Settings…** in the menu | Settings, inside the Hub |
| **Snippets** | Short phrases that expand to longer text, written as `trigger phrase -> text to type`. Applied when Live typing is off | Snippets |
| **Speak selection** | ⌃⌥S, which reads the selected text aloud | No equivalent |
| **Speech model** | The model that turns your voice into text. CodeWithVoice offers three sizes of Whisper, and they run on your Mac | Not selectable. Flow transcribes on its servers |
| **Spoken summaries** | One-sentence summaries of Claude Code's replies, read aloud | No equivalent |
| **Style per app** | The tone AI edit uses for one app: `neutral`, `formal`, `casual`, `code`, or `off` | Styles. Flow assigns them by category of app |
| **Text cleanup** | Three fixed rules that run on your Mac: remove filler words, turn spoken punctuation into symbols, and format numbered lists. Applied when Live typing is off | Remove fillers, Auto punctuation, and Numbered lists, which Flow does with AI |
| **Vocabulary** | Names and terms given to the speech model so that it spells them correctly. It adds hints and replaces nothing | Dictionary covers this in Flow. CodeWithVoice keeps the two apart because the vocabulary gives the speech model hints and the dictionary replaces text afterward |

## Wispr Flow features that CodeWithVoice doesn't have

| Wispr Flow feature | Status in CodeWithVoice |
|---|---|
| Whisper mode for very quiet speech | Not built. Speech at low volume is transcribed normally, but whispering hasn't been tested |
| Context Awareness | CodeWithVoice reads only which app has keyboard focus, to choose the style |
| File tagging and syntax awareness in editors | Not built |
| Shared dictionaries, shared snippets, and usage dashboards for teams | Not planned |
| Windows, iPhone, and Android apps | Not planned |
