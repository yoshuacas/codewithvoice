# Choose how text appears

CodeWithVoice can put text into your app in two ways. The **Live typing** setting chooses between them.

| | Live typing on (default) | Live typing off |
|---|---|---|
| While you speak | Words are typed into the app, about 2.5 seconds behind your voice | Words appear in the Flow Bar only |
| When you release the dictation key | The remaining words are typed | The whole text is pasted at once |
| Text cleanup, dictionary, snippets, AI edit | Not applied | Applied before the text is pasted |
| Clipboard | Not used | Used for the paste, then restored |

Turn Live typing off if you want cleaned-up text. Leave it on if you want to see words land in the app while you talk and you don't need them edited.

## Switch

Click the menu bar icon and choose **Live typing**, or open **Settings… → Dictation** and use the **Live typing** switch. The change applies to your next dictation.

## Why text cleanup needs Live typing off

A word that Live typing has typed into your app stays there. CodeWithVoice can't take it back without the risk of deleting something you typed in the meantime. Text cleanup and AI edit rewrite whole sentences, so CodeWithVoice applies them only when Live typing is off and it has the complete text before typing any of it.

## What to expect with Live typing on

- Words arrive in groups about every 2.5 seconds. The speech model transcribes the whole recording again every 2.5 seconds and types a word only after two passes in a row agree on it.
- A dictation shorter than about 5 seconds is typed all at once when you release the dictation key, because no word has been confirmed twice by then.
- On a long dictation the groups arrive less often, because each pass covers more audio.
- Keep the cursor in the field you are dictating into. The keystrokes go to whichever app has keyboard focus.

## Change the timing from source

If you run CodeWithVoice from a source checkout, two values in `src/voicebar/streaming.py` control Live typing:

- `interval` (default `2.5` seconds) is the time between passes. A lower value types sooner and uses more CPU.
- `HOLDBACK_WORDS` (default `1`) is how many words at the end of each pass are held back. Raise it to `2` if a wrong word is typed now and then. Each word then waits for one more pass.
