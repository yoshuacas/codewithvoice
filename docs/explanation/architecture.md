# Architecture

CodeWithVoice is one process. The menu bar icon, the keyboard listener, the microphone, the speech model, the speaking voice, and the code that types into other apps all run inside it.

## Why one process and a small model

The first version used Gemma, a 10 GB multimodal model, as the speech model. It ran in a background server that the menu bar app called over HTTP. Gemma transcribed accurately. On a 32 GB Mac with a browser and an editor open, the model didn't fit in memory. macOS moved it to swap, swap grew to 44 GB, and transcription ran 50 times slower than it should have.

We replaced Gemma with Whisper small, quantized to 4 bits, which is a 200 MB download. It transcribes 9 to 30 times faster than real time on an M2 Pro. With a model that size, the server had no purpose, so we removed it. One lock makes sure that only one model call runs at a time.

A separate server would make sense again only if several apps had to share the models, and none do.

## From key press to text

```text
dictation key ─► microphone ─► speech model ─► text cleanup or AI edit ─► paste
                     │              │
                     │              └─► Flow Bar preview (every 2.5 s)
                     └─► Flow Bar level
```

1. **The key press.** The keyboard listener's callback runs on the thread that delivers every key event to the app. A slow callback there blocks every shortcut, so the callback changes one state variable and starts a worker thread.
2. **The microphone.** The worker opens the microphone and drops the first half second, which on a MacBook is silence followed by a pop. [Microphone and key handling](reliability.md) covers this.
3. **The speech model.** While you speak, the model transcribes the recording so far every 2.5 seconds. That text goes to the Flow Bar and, if Live typing is on, to the app. When you release the key, the model transcribes the whole recording once more, and that pass produces the final text.
4. **Dictionary, text cleanup, snippets.** If Live typing is off, the final text goes through the dictionary, then text cleanup or AI edit, then snippets.
5. **Typing.** CodeWithVoice pastes the result into the app that has keyboard focus.

## Live typing with a model that can't stream

Whisper transcribes complete recordings. It has no mode that emits words as they are spoken. To type while you speak, CodeWithVoice transcribes the whole recording again every 2.5 seconds and compares each pass with the one before:

1. Whisper revises recent words as the recording grows. CodeWithVoice treats a word as confirmed only when two passes in a row agree on it and on every word before it.
2. Confirmed words are typed into the app as keystrokes. A typed word is never taken back.
3. When you release the key, a final pass transcribes the whole recording, and CodeWithVoice types the words that come after the confirmed ones.

Three details keep the typed text correct:

- **The last word is held back.** The recording usually ends in the middle of a word, and Whisper guesses the fragment, for example "seem" for "seems". CodeWithVoice never confirms the last word of a pass.
- **Passes are matched by content.** When Whisper revises a word that has already been typed, the new pass is lined up with the typed text by matching runs of words. Matching by position would repeat or drop the words around the revision.
- **Repeated words are refused.** Over silence, Whisper sometimes produces one word again and again. Two passes agree on that output, so agreement alone would confirm it. CodeWithVoice refuses to type a third copy of the same word in a row, skips a pass when no new sound has arrived, and discards the segments that Whisper itself marks as unlikely to be speech.

Text arrives in groups about 2.5 seconds behind your voice. Word-by-word output needs a model built for streaming. We kept Whisper for its accuracy and accepted the delay.

## Why text cleanup needs Live typing off

Text cleanup and AI edit change words anywhere in the sentence. "Meet at two, actually make that three" becomes "Meet at three", which removes words from the middle. Live typing has already typed those words into your app by the time the sentence ends, and CodeWithVoice doesn't delete text from other apps.

With Live typing off, nothing is typed until you release the key. The words appear in the Flow Bar while you speak, and CodeWithVoice cleans the complete text and pastes it once.

## Paste for finished text, keystrokes for Live typing

Finished text is pasted. CodeWithVoice saves everything on the clipboard, puts the text there, sends ⌘V, and puts the earlier contents back. A paste delivers a paragraph in one step.

Live typing sends keystrokes. A paste every 2.5 seconds would overwrite the clipboard again and again while you work.

Password fields and other secure fields refuse both. CodeWithVoice shows a notification and leaves the text on the clipboard.

## Finished text passes through five stages

Each stage is a function that takes text and returns text. CodeWithVoice runs them in a fixed order: the dictionary, the three text cleanup rules (filler words, spoken punctuation, numbered lists), and snippets. If a stage fails, CodeWithVoice logs the error and passes the text to the next stage unchanged. Snippets run last so that a link or signature you saved isn't altered by the other rules.

When AI edit is on, Claude replaces the three text cleanup rules. If the request fails, takes longer than 4 seconds, or returns text much longer than what you said, CodeWithVoice runs the three rules for that dictation.

## AI edit runs in your AWS account

CodeWithVoice calls Claude Haiku through Amazon Bedrock with the AWS profile you choose. We call Bedrock with your profile because the app then needs no API key and no service of its own, and your AWS account governs the request. The prompt marks your words as text to type, so a dictated question is typed as a question.

## The settings window has no web server

The settings window is a web page shown in a `WKWebView`. The page sends requests to the app through a WebKit message handler, and the app answers by calling a JavaScript function on the page. No port is opened. We used a message handler to keep the rule that CodeWithVoice has no server of any kind.
