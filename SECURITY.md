# Security policy

## Supported versions

We fix security problems on the `main` branch and include the fixes in the next release. Older releases don't receive fixes.

## Report a vulnerability

Report it privately through GitHub: open the repository's **Security** tab and click **Report a vulnerability**, or go to <https://github.com/yoshuacas/codewithvoice/security/advisories/new>. Don't open a public issue.

<!-- TODO: confirm that private vulnerability reporting is enabled for this repository (Settings → Code security). -->

Include the version, your macOS version, and the steps that show the problem.

## What to report

CodeWithVoice holds the Microphone, Input Monitoring, and Accessibility permissions, so these are the problems we most want to hear about:

- The microphone is open while neither the Flow Bar nor the `🔴` or `🎙` menu bar icon is showing.
- Audio leaves the Mac under any setting.
- Dictated text leaves the Mac while **AI edit** and **Command Mode** are off.
- Dictated text is written to the log file or included in **Copy diagnostics**.
- Text is typed or pasted into an app without a dictation, a Command Mode request, or ⌃⌥V.
- A file placed in `~/.config/codewithvoice/` or `~/.local/state/codewithvoice/` makes the app run code.

[Privacy](https://yoshuacas.github.io/codewithvoice/explanation/privacy/) lists what the app stores and sends by design.
