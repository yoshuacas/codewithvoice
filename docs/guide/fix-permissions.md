# Fix a dictation key that does nothing

## 1. Check the three permissions

Click the menu bar icon and open **Settings… → Permissions**. Each row must read **Allowed**.

| Permission | What you see when it is missing |
|---|---|
| Input Monitoring | Nothing happens when you press the dictation key or ⌃⌥S |
| Microphone | The menu bar icon stays at `⚠` and a "Microphone error" notification appears |
| Accessibility | The Flow Bar appears and the recording is transcribed, but no text is typed. A "Paste blocked" notification can appear |

Click **Open System Settings** next to a missing permission and turn on **CodeWithVoice** in the pane that opens. If CodeWithVoice isn't in the Accessibility list, click **+** and add it from Applications. macOS doesn't ask for Accessibility by itself.

If you run CodeWithVoice from a terminal with `make run`, macOS assigns the permissions to the terminal app. Allow them for Terminal, iTerm2, or whichever terminal you use.

## 2. Quit and reopen the app

Click the menu bar icon, choose **Quit**, and open CodeWithVoice again.

CodeWithVoice reads Input Monitoring and Accessibility once, when it starts. A permission you allow while it is running has no effect until the next launch. Microphone takes effect immediately.

## 3. Reset permissions after replacing the app

If you replaced the app with a build signed by a different identity, macOS keeps the old permission records and denies the new build without asking. This happens after every rebuild from source unless you [keep permissions across rebuilds](#keep-permissions-across-rebuilds).

Remove the old records, open the app, and allow the permissions again:

```bash
tccutil reset Accessibility io.github.yoshuacas.codewithvoice
tccutil reset ListenEvent   io.github.yoshuacas.codewithvoice
tccutil reset Microphone    io.github.yoshuacas.codewithvoice
```

`ListenEvent` is the name `tccutil` uses for Input Monitoring.

## 4. Read what the app reports

- **The `Status:` line.** The first item in the menu keeps the reason for the last error, even if you missed the notification.
- **A `⚠` icon that stays.** The microphone couldn't be opened. If the status mentions `PaErrorCode -9986`, an audio device was connected or removed and CodeWithVoice still has the old device list. Choose a device under **Microphone** in the menu, or quit and reopen the app.
- **A `🟡` icon.** Dictation works, but an AI feature is on and Claude can't be reached. See [When Claude can't be reached](ai-edit.md#when-claude-cant-be-reached).
- **Copy diagnostics.** This menu item copies a report to the clipboard with the app version, the state of each permission, the audio devices, and the last 150 lines of the log. The log contains timings and errors, and never the text you dictated.
- **The log file.** The installed app writes to `~/Library/Logs/CodeWithVoice.log`. From a source checkout, the same lines appear in the terminal.

## Other cases

**Text appears in some fields and not others.** Password fields and other secure fields refuse typed and pasted input from any app. CodeWithVoice leaves the text on the clipboard so you can paste it yourself.

**⌃⌥S reads nothing.** CodeWithVoice copies your selection with ⌘C after you let go of Control and Option. If you keep them held for more than a second, the copy fails in most apps. Release the keys as soon as you have pressed them.

**"Thank you" or "Bye" appears when you didn't dictate.** Versions before 0.5.1 transcribed a brief, accidental press of the dictation key as a stock phrase. Update to the current version.

## Keep permissions across rebuilds

If you build the app yourself, `make app` signs with a new temporary identity on every build unless your keychain holds a certificate named `CodeWithVoice Signing`. macOS ties permissions to the identity that signed the app, so with that certificate every build keeps its permissions.

Create the certificate once:

```bash
openssl req -x509 -newkey rsa:2048 -keyout key.pem -out cert.pem -days 3650 -nodes \
  -subj "/CN=CodeWithVoice Signing" \
  -addext "keyUsage=critical,digitalSignature" \
  -addext "extendedKeyUsage=critical,codeSigning" \
  -addext "basicConstraints=critical,CA:false"
openssl pkcs12 -export -legacy -out cert.p12 -inkey key.pem -in cert.pem \
  -passout pass:tmpimport -name "CodeWithVoice Signing"
security import cert.p12 -k ~/Library/Keychains/login.keychain-db \
  -P tmpimport -T /usr/bin/codesign
security add-trusted-cert -r trustRoot -p codeSign \
  -k ~/Library/Keychains/login.keychain-db cert.pem
rm key.pem cert.pem cert.p12
```

The `-legacy` flag is required because the macOS `security` tool can't read the default format OpenSSL 3 writes. `security add-trusted-cert` can ask for your login password.

Then:

1. Run `make app`. The build prints `==> Signing as: CodeWithVoice Signing`. Click **Always Allow** if macOS asks whether `codesign` can use the key.
2. Install the build, reset the permissions once with the three `tccutil` commands above, and allow them again.

To sign with a certificate that has another name, run `SIGN_IDENTITY="<name>" make app`.
