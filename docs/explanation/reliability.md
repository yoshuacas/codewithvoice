# Microphone and key handling

The microphone and the dictation key have failed in six ways. Each section gives the failure and what CodeWithVoice does about it.

## Audio devices change while the app runs

PortAudio, the audio library CodeWithVoice uses, reads the list of audio devices once, when it starts. On a Mac that list changes during the day: an iPhone offers itself as a microphone, AirPods connect, and Teams and Zoom register virtual devices. After a change, PortAudio's copy is out of date, and every attempt to open the microphone fails with `PaErrorCode -9986` until the app restarts.

CodeWithVoice compares the live device list from macOS with PortAudio's copy at three points and reloads PortAudio when they differ:

- every 3 seconds while idle,
- when you press the dictation key, before the microphone opens,
- after a failed open, followed by one more attempt.

A reload closes every open audio stream, so CodeWithVoice skips it while a recording is in progress or while it is speaking.

## The microphone starts with silence and a pop

On a MacBook, the built-in microphone delivers about half a second of digital silence when it opens, then a loud pop of about 80 milliseconds, then real sound. A brief press of the dictation key used to record only the silence and the pop. Whisper transcribes that as a short stock phrase, usually "Thank you." or "Bye.", and CodeWithVoice typed it into the app that had keyboard focus.

CodeWithVoice now does three things:

- It removes the silence and the pop from the start of every recording. Anything you say in the first half second after pressing the key is removed with them.
- It discards a recording with less than 0.3 seconds of audio and doesn't transcribe it.
- It cancels the recording if you press another key within 1 second of the dictation key, because that press was a keyboard shortcut.

## Whisper invents phrases over silence

Whisper can return a short phrase for audio that contains no speech. The larger Turbo models return "Thank you." for a second of silence and report full confidence in it. Their confidence scores for the invented phrase and for the spoken one are the same.

When the speech model returns three words or fewer, CodeWithVoice checks the audio. Speech has bursts of sound that stand out from the background of the same recording, and steady noise doesn't. If the recording has no such bursts, CodeWithVoice discards the text. It checks only short results, so a long dictation in a noisy room is never discarded.

## Opening and closing the microphone can block

Calls into the macOS audio system can wait forever on an internal lock. CodeWithVoice has seen this when closing a stream and, afterward, when opening the next one.

It makes each call on a helper thread and waits 3 seconds for a close and 5 seconds for an open. If the call hasn't returned, CodeWithVoice keeps the audio it already has and transcribes it. A stream that never closed keeps the microphone open, and only ending the process releases it, so the installed app restarts itself.

## A key release can be missed

macOS sometimes fails to deliver the event that says a key was released. Without that event, a push-to-talk recording would continue with the microphone open.

While you hold the dictation key, CodeWithVoice asks macOS every 100 milliseconds whether the key is still down. After three answers of "up" in a row, it ends the recording as if you had released the key.

macOS offers several ways to ask that question, and none of them is right on every Mac. CodeWithVoice tries five when the recording starts and watches the ones that report the key as down. Its own typing can change some of those answers, because the keystrokes it sends carry no modifier keys. It ignores answers taken while it is typing and stops trusting any that change afterward.

With Live typing on, some Macs are left with no trustworthy answer after the first words are typed. For that case, and for hands-free mode, where no key is held, CodeWithVoice stops any recording after 10 minutes.

## A recording that can't finish

Every 5 seconds, CodeWithVoice checks whether a recording has been opening the microphone for more than 30 seconds or transcribing for more than 3 minutes. Both are longer than any step is allowed to take. When it finds one, it logs a `[health]` line and the installed app restarts itself.
