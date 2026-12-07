# Record an interview

Interview recording captures a long conversation and saves it as a transcript and an audio file. It types nothing into other apps, and it runs until you stop it.

## Record

1. Wait for the menu bar icon to show `●`.
2. Click the menu bar icon and choose **Start interview recording**. The icon changes to `🎙`, and the `Status:` line shows the elapsed time and a word count.
3. Hold the conversation. CodeWithVoice adds to the transcript file about every 30 seconds.
4. Click the menu bar icon and choose **Stop interview recording**. The icon shows `⏳` while the last part is transcribed. A notification gives the path of the saved transcript.

To capture everyone in a room, use a microphone that picks up the room, such as a conference speakerphone, and choose it under **Microphone** in the menu before you start.

## Find the files

CodeWithVoice saves two files in `~/Documents/codewithvoice-interviews/`, named by the start time:

| File | Contents |
|---|---|
| `interview_2026-06-26_14-30-05.txt` | The transcript, with one `[m:ss] text` line for each 30 seconds or so |
| `interview_2026-06-26_14-30-05.wav` | The audio, 16 kHz mono |

Both files are written to disk as the recording runs. If the app quits or crashes, you keep everything recorded up to that point, and you can transcribe the `.wav` file again later.

## Limits

- The transcript has no speaker labels, because the speech model doesn't identify who is speaking.
- CodeWithVoice leaves a nearly silent 30-second stretch out of the transcript, because the speech model tends to invent words over silence.
- Dictation and ⌃⌥S don't work during an interview recording, because it keeps the microphone open. Stop the recording first.
- The transcript is about 30 seconds behind the conversation.
