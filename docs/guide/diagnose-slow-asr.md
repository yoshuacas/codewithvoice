# Fix slow transcription

With the default speech model, a pass over a 4-second dictation takes about 0.16 seconds. If it takes several seconds, or Live typing falls far behind your voice, macOS has probably moved the speech model out of memory.

## 1. Read the timing in the log

CodeWithVoice logs one line for each transcription pass. Open `~/Library/Logs/CodeWithVoice.log`, or run `make run` from a source checkout and watch the terminal:

```text
[asr] 6.1s audio in 0.45s (rtf=13.6x)
```

`rtf` is seconds of audio divided by seconds of computing. The default speech model reaches 9 to 30 on an M2 Pro. A value that stays below 3 points to a problem.

## 2. Check whether the speech model is in memory

Run this while the app is open:

```bash
ps -o rss,vsz,comm -p "$(pgrep -f 'CodeWithVoice.app/Contents/MacOS/codewithvoice$')"
```

From a source checkout, use `pgrep -f 'python -m voicebar'` in place of the `pgrep` above.

`rss` is the memory the app holds in RAM, in kilobytes. With the default speech model loaded and in use it is several hundred megabytes. If it shows tens of megabytes, macOS has written the speech model to swap, and each pass has to read it back from disk. Transcription can be 10 to 50 times slower in that state.

## 3. Free memory

Close the apps that use the most memory, such as browsers with many tabs, editors, and other machine-learning tools, or restart the Mac. Changing CodeWithVoice settings doesn't help, because the speech model itself isn't slow.

If your Mac is often short on memory, keep the **Small** speech model. The Turbo models need two to four times as much.

## What CodeWithVoice does about it

When the speech model hasn't run for 2 minutes, pressing the dictation key starts a one-second warm-up pass in the background. The pass brings the speech model back into memory while you are still speaking. The log shows how long it took:

```text
[asr] pre-warmed in 3.10s after 840s idle
```

A warm-up that takes seconds confirms that the speech model was out of memory.

## A slow first pass is normal

The first pass after the app starts is often several times slower than the ones that follow.
