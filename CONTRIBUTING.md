# Contributing to CodeWithVoice

CodeWithVoice is a Python 3.12 app for macOS on Apple Silicon. You need [uv](https://docs.astral.sh/uv/). The speaking voice also needs [Homebrew](https://brew.sh).

[AGENTS.md](./AGENTS.md) records the rules the code follows and the reason for each one. Read the section for the area you are changing before you start.

## Set up

```bash
git clone https://github.com/yoshuacas/codewithvoice.git
cd codewithvoice
make install
make espeak
```

## Run the tests

```bash
make test    # unit tests: no microphone, model, or desktop session needed
make smoke   # loads both models, transcribes samples/Example.ogg, and synthesizes one sentence
```

`make test` takes a few seconds. `make smoke` downloads the models the first time.

## Run the app from source

```bash
make run
```

The menu bar shows `⏳` and then `●`. macOS assigns the Microphone, Input Monitoring, and Accessibility permissions to your terminal app, so allow them there.

## Build the app

```bash
make app   # dist/CodeWithVoice.app
make dmg   # dist/CodeWithVoice-<version>.dmg
```

`make app` signs the build with a temporary identity unless your keychain has a certificate named `CodeWithVoice Signing`. [Keep permissions across rebuilds](https://yoshuacas.github.io/codewithvoice/guide/fix-permissions/#keep-permissions-across-rebuilds) explains how to create one.

## Publish a release

1. Set the new version in `pyproject.toml` and run `uv lock`.
2. Build the app, copy it to Applications, and check that it starts and dictates:

    ```bash
    make app
    ```

3. Package the app you checked. The script writes the DMG and its checksum file to `dist/`:

    ```bash
    ./scripts/build-dmg.sh
    ```

    Don't use `make dmg` here, because it builds the app again first.

4. Publish both files. `install.sh` downloads them by these names:

    ```bash
    gh release create v<version> \
      dist/CodeWithVoice-<version>.dmg \
      dist/CodeWithVoice-<version>.dmg.sha256 \
      --title "CodeWithVoice <version>" --notes-file <notes.md>
    ```

The build fails if any file in the app contains your home folder or repository path, so a release never carries them.

## Check your change

```bash
make test
uvx ruff check src/
```

`ruff` reports 17 findings that were there before this guide was written. Don't add to them.

The unit tests can't cover the dictation key, the microphone, or the Flow Bar. If your change touches one of them, run the app and dictate a sentence of at least 10 seconds with Live typing on and again with it off.

## Fix a bug

Write a failing test first when the bug can be reproduced without hardware. Use `tests/test_recorder.py`, which drives the recorder through a fake audio library, or `tests/test_ptt_flow.py`, which drives the dictation state machine with a fake recorder, as a model.

## Add a text cleanup rule

1. Add cases to `tests/test_cleanup.py`: the sentences the rule must change, and sentences it must leave alone.
2. Write the rule in `src/voicebar/cleanup.py` as a function that takes text and returns text.
3. Add it to `CLEANUP_STAGES` in `src/voicebar/app.py`. If it needs a switch, add a config key in `src/voicebar/state.py`, a `validate_setting` branch, and a control in `src/voicebar/ui/settings.html`.
4. Document it in `docs/guide/clean-up-dictation.md`.

## Change the documentation

```bash
make docs   # serves the site at http://127.0.0.1:8000
```

Update the matching page under `docs/` in the same change as any change a user can see. Use the terms in the [glossary](./docs/reference/glossary.md), one term per concept.

## Report a bug

Open an [issue](https://github.com/yoshuacas/codewithvoice/issues). Choose **Copy diagnostics** from the menu and paste the report into the issue. Read it first. It contains the names of your audio devices and your AWS profile name. It doesn't contain the text you dictated.

## Commit messages

Write the subject as an imperative sentence under 72 characters, such as "Strip the microphone's startup pop". In the body, say what was wrong and how the change fixes it.
