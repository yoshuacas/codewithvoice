"""Where the dictated text is going: the frontmost application."""

from __future__ import annotations


def frontmost_bundle_id() -> str | None:
    """Bundle identifier of the app with keyboard focus (e.g.
    "com.apple.mail"), or None if it can't be read."""
    try:
        from AppKit import NSWorkspace

        app = NSWorkspace.sharedWorkspace().frontmostApplication()
        return str(app.bundleIdentifier()) if app is not None else None
    except Exception:  # noqa: BLE001
        return None
