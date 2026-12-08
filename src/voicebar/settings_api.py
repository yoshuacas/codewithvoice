"""What the settings window can ask the app to do.

A plain object with one method per request, so it can be tested with a fake
app and no window. `call()` is the only entry point the bridge uses: it never
raises, and answers every request through `reply` exactly once — possibly
later and from another thread (the AI connection test).
"""

from __future__ import annotations

import os
import subprocess
import threading
from collections.abc import Callable
from pathlib import Path

from . import clips, diagnostics, history, llm, permissions, replacements, vocabulary

# kind -> (path, template shown while the file doesn't exist yet)
FILES: dict[str, tuple[Path, str]] = {
    "vocabulary": (vocabulary.VOCABULARY_PATH, vocabulary.TEMPLATE),
    "dictionary": (replacements.DICTIONARY_PATH, replacements.DICTIONARY_TEMPLATE),
    "snippets": (replacements.SNIPPETS_PATH, replacements.SNIPPETS_TEMPLATE),
}
MAX_FILE_CHARS = 200_000


class SettingsAPI:
    def __init__(self, app, files: dict[str, tuple[Path, str]] | None = None) -> None:
        self._app = app
        self._files = files or FILES

    def call(self, method: str, params: dict, reply: Callable[[dict], None]) -> None:
        handler = getattr(self, f"do_{method}", None)
        if handler is None:
            reply({"error": f"Unknown request: {method}"})
            return
        try:
            result = handler(reply=reply, **params)
        except Exception as e:  # noqa: BLE001
            print(f"[settings] {method} failed: {e}", flush=True)
            reply({"error": str(e)})
            return
        if result is not None:  # None = the handler replies itself, later
            reply(result)

    # ---------- requests ----------

    def _state(self) -> dict:
        state = self._app.settings_state()
        state["files"] = {kind: self._read(kind) for kind in self._files}
        state["permissions"] = permissions.status()
        state["stats"] = history.stats()
        return state

    def _read(self, kind: str) -> str:
        path, template = self._files[kind]
        try:
            return path.read_text(encoding="utf-8")
        except OSError:
            return template

    def do_state(self, reply) -> dict:
        return {"state": self._state()}

    def do_set(self, reply, key: str, value) -> dict:
        error = self._app.apply_setting(key, value)
        return {"error": error, "state": self._state()}

    def do_save_file(self, reply, kind: str, text: str) -> dict:
        if kind not in self._files:
            return {"error": f"Unknown file: {kind}"}
        if not isinstance(text, str) or len(text) > MAX_FILE_CHARS:
            return {"error": "That text is too long to save."}
        path, _template = self._files[kind]
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(path.name + ".tmp")
        tmp.write_text(text, encoding="utf-8")
        os.replace(tmp, path)  # atomic: a dictation never reads a half-written file
        return {"error": None}

    def do_history(self, reply, query: str = "") -> dict:
        return {"rows": history.search(str(query)), "stats": history.stats()}

    def do_history_delete(self, reply, id: int) -> dict:
        history.delete(int(id))
        return {"error": None}

    def do_history_clear(self, reply) -> dict:
        history.clear()
        return {"error": None}

    def do_copy(self, reply, text: str) -> dict:
        diagnostics.copy_to_clipboard(str(text))
        return {"error": None}

    def do_open_privacy(self, reply, name: str) -> dict:
        permissions.open_pane(name)
        return {"error": None}

    def do_reveal(self, reply, what: str) -> dict:
        targets = {"clips": clips.CLIPS_DIR, "log": diagnostics.LOG_PATH}
        if what not in targets:
            return {"error": f"Unknown location: {what}"}
        path = targets[what]
        if not path.exists():
            return {"error": f"{path} does not exist yet."}
        subprocess.Popen(["/usr/bin/open", "-R" if path.is_file() else "--", str(path)])
        return {"error": None}

    def do_test_ai(self, reply) -> None:
        """Ask Claude for one word with the current AI settings. Replies when
        the answer (or the failure) arrives."""
        options = self._app._llm_options()

        def _run() -> None:
            try:
                llm.complete("Reply with: ok", "ok", max_tokens=8, timeout=15.0, **options)
            except llm.LLMError as e:
                self._app._set_ai_error(str(e))
                reply({"error": str(e)})
                return
            self._app._set_ai_error(None)
            reply({"error": None})

        threading.Thread(target=_run, daemon=True).start()
