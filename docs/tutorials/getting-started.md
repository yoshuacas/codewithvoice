# Install and dictate

In this tutorial you install CodeWithVoice, allow the three permissions it needs, and dictate a sentence into TextEdit. It takes about 10 minutes, and most of that is a one-time download of the two models.

You need a Mac with Apple Silicon and macOS 14 or later.

## 1. Install the app

=== "One command"

    Open Terminal and run:

    ```bash
    curl -fsSL https://raw.githubusercontent.com/yoshuacas/codewithvoice/main/install.sh | sh
    ```

    The script downloads the latest release, which is about 550 MB, and checks it against the checksum published with the release. It then copies **CodeWithVoice** to Applications and opens it. It doesn't ask for a password. You can read [install.sh](https://github.com/yoshuacas/codewithvoice/blob/main/install.sh) before you run it.

    macOS shows no "can't be opened" warning for an app installed this way, because `curl` doesn't mark files as downloaded from the internet.

    Run the same command again to update to a newer release.

=== "Download"

    1. Open the [Releases page](https://github.com/yoshuacas/codewithvoice/releases) and download `CodeWithVoice-<version>.dmg`.
    2. Open the file and drag **CodeWithVoice** to **Applications**.

    Releases aren't notarized by Apple, so macOS blocks the first launch of an app downloaded in a browser. To allow it:

    - **macOS 15 or later:** double-click the app and dismiss the warning. Open **System Settings → Privacy & Security**, scroll down, and click **Open Anyway**.
    - **macOS 14:** right-click the app, choose **Open**, and click **Open** again.

    You can also remove the block from a terminal:

    ```bash
    xattr -dr com.apple.quarantine /Applications/CodeWithVoice.app
    ```

=== "Build from source"

    You need [Homebrew](https://brew.sh) and [uv](https://docs.astral.sh/uv/getting-started/installation/).

    ```bash
    git clone https://github.com/yoshuacas/codewithvoice.git
    cd codewithvoice
    make install
    make espeak
    make app
    cp -R dist/CodeWithVoice.app /Applications/
    ```

    `make espeak` installs `espeak-ng`, which the speaking voice uses for words it doesn't know. `make app` builds `dist/CodeWithVoice.app`, which takes a few minutes.

    A build you make yourself is signed with a new identity each time, so macOS asks for the permissions again after every rebuild. [Keep permissions across rebuilds](../guide/fix-permissions.md#keep-permissions-across-rebuilds) shows how to avoid that.

## 2. Open CodeWithVoice

Open **CodeWithVoice** from Applications. The install command has already opened it for you. The app has no Dock icon and no window. Look for `⏳` in the menu bar.

The first launch downloads two models from Hugging Face: the speech model (about 200 MB) and the speaking voice (about 300 MB). A notification tells you the download has started. When the menu bar icon changes to `●`, the app is ready. Later launches take 10 to 20 seconds.

## 3. Allow the three permissions

When a permission is missing, the settings window opens on the **Permissions** tab and shows the state of each one.

| Permission | What CodeWithVoice uses it for |
|---|---|
| Microphone | To hear you |
| Input Monitoring | To notice when you hold the dictation key |
| Accessibility | To type and paste text into other apps |

1. Click **Open System Settings** next to each permission that isn't allowed, and turn on **CodeWithVoice** in the pane that opens. macOS asks for Microphone by itself the first time you dictate. If CodeWithVoice isn't listed under Accessibility, click **+** and add it from Applications.
2. Quit CodeWithVoice from its menu and open it again. The app reads Input Monitoring and Accessibility only when it starts.
3. Open **Settings… → Permissions** from the menu. All three rows read **Allowed**.

## 4. Dictate a sentence

1. Open TextEdit and click in a document.
2. Hold **Right Option**. The menu bar icon turns to `🔴` and the Flow Bar appears at the bottom of the screen.
3. Wait about half a second, then say: "Hello world, this is my first dictation."
4. Release the key.

The Flow Bar shows a `✓` and the sentence is in your document.

The microphone needs about half a second to start, and words spoken before then aren't captured. The bars in the Flow Bar move once it is listening.

If nothing happened, see [Fix a dictation key that does nothing](../guide/fix-permissions.md).

## 5. Try hands-free mode

1. Tap **Right Option** twice, quickly. The Flow Bar reads `Hands-free: tap Right Option to stop`.
2. Take your hand off the keyboard and say two or three sentences.
3. Tap **Right Option** once.

Press **Esc** during a recording to cancel it. Nothing is typed.

## 6. Hear it read back

Select the text you dictated and press **⌃⌥S** (Control, Option, S). CodeWithVoice reads the selection aloud.

## Next steps

- You dictated with Live typing on, which types words as you speak and leaves them exactly as heard. To get filler words removed and punctuation by voice, [turn Live typing off and choose your text cleanup rules](../guide/clean-up-dictation.md).
- If names and technical terms come out wrong, [add them to your vocabulary](../guide/improve-accuracy.md).
- If you use Claude Code, [dictate your prompts and hear a summary of each reply](../guide/claude-code-voice.md).
- To have CodeWithVoice running after every restart, turn on **Start at login** under **Settings… → General**.
