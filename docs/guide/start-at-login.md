# Start at login

## The installed app

Click the menu bar icon, open **Settings… → General**, and turn on **Start at login**. CodeWithVoice registers itself as a Login Item, which you can also see under **System Settings → General → Login Items & Extensions**. Turn the switch off to remove it.

## A source checkout

The **Start at login** switch appears only in the installed app, because macOS registers Login Items for app bundles. From a source checkout, use the script:

```bash
make login          # register the Login Item
make login-remove   # remove it
```

`make login` writes a `start.command` launcher in the repository and registers it as a Login Item. You can run it again at any time. To check the current state:

```bash
./scripts/login-item.sh status
```

macOS opens `.command` files in Terminal, so the Microphone, Accessibility, and Input Monitoring permissions must be allowed for **Terminal**. If you usually run CodeWithVoice from another terminal app, you will allow them a second time for Terminal. The installed app holds its own permissions and doesn't have this problem.
