"""The settings window: a WKWebView showing ui/settings.html.

The page talks to the app through a script-message bridge (no HTTP server, no
socket): JavaScript posts `{id, method, params}`, SettingsAPI handles it, and
the answer goes back through `window.__cwvReply(id, result)`.

Everything here runs on the main thread; replies arriving from other threads
are marshalled with AppHelper.callAfter.
"""

from __future__ import annotations

import json
from importlib import resources

import objc
from AppKit import (
    NSApp,
    NSBackingStoreBuffered,
    NSMakeRect,
    NSMenu,
    NSMenuItem,
    NSWindow,
)
from Foundation import NSObject
from PyObjCTools import AppHelper
from WebKit import WKUserContentController, WKWebView, WKWebViewConfiguration

from .settings_api import SettingsAPI

_STYLE_TITLED = 1 << 0
_STYLE_CLOSABLE = 1 << 1
_STYLE_MINIATURIZABLE = 1 << 2
_STYLE_RESIZABLE = 1 << 3
BRIDGE_NAME = "cwv"
WIDTH, HEIGHT = 860.0, 620.0


class _Bridge(NSObject, protocols=[objc.protocolNamed("WKScriptMessageHandler")]):
    """Receives messages posted by the page and hands them to a callable."""

    def initWithHandler_(self, handler):
        self = objc.super(_Bridge, self).init()  # noqa: PLW0642
        if self is None:
            return None
        self._handler = handler
        return self

    def userContentController_didReceiveScriptMessage_(self, _controller, message):
        self._handler(str(message.body()))


def _install_edit_menu() -> None:
    """⌘C/⌘V/⌘X/⌘A/⌘Z in the page's text fields, and ⌘W to close.

    A menu-bar-only app has no main menu, and AppKit routes those shortcuts
    through the main menu's key equivalents — without one, paste does nothing
    in a text field.
    """
    if NSApp.mainMenu() is not None:
        return
    main = NSMenu.alloc().init()
    app_item = NSMenuItem.alloc().init()
    app_item.setSubmenu_(NSMenu.alloc().init())
    main.addItem_(app_item)
    edit_item = NSMenuItem.alloc().init()
    edit = NSMenu.alloc().initWithTitle_("Edit")
    for title, action, key in (
        ("Undo", "undo:", "z"),
        ("Redo", "redo:", "Z"),
        ("Cut", "cut:", "x"),
        ("Copy", "copy:", "c"),
        ("Paste", "paste:", "v"),
        ("Select All", "selectAll:", "a"),
        ("Close", "performClose:", "w"),
    ):
        edit.addItemWithTitle_action_keyEquivalent_(title, action, key)
    edit_item.setSubmenu_(edit)
    main.addItem_(edit_item)
    NSApp.setMainMenu_(main)


class SettingsWindow:
    def __init__(self, app) -> None:
        self._api = SettingsAPI(app)
        self._window = None
        self._webview = None
        self._bridge = None
        self._loaded = False
        self._pending_tab: str | None = None

    def show(self, tab: str = "general") -> None:
        """Open (or bring forward) the window on `tab`. Main thread only."""
        self._ensure()
        if self._loaded:
            self._js(f"window.cwvShow({json.dumps(tab)})")
        else:
            self._pending_tab = tab  # the page asks for it when it has loaded
        NSApp.activateIgnoringOtherApps_(True)
        self._window.makeKeyAndOrderFront_(None)

    # ---------- internals ----------

    def _ensure(self) -> None:
        if self._window is not None:
            return
        _install_edit_menu()
        self._bridge = _Bridge.alloc().initWithHandler_(self._on_message)
        controller = WKUserContentController.alloc().init()
        controller.addScriptMessageHandler_name_(self._bridge, BRIDGE_NAME)
        config = WKWebViewConfiguration.alloc().init()
        config.setUserContentController_(controller)
        rect = NSMakeRect(0, 0, WIDTH, HEIGHT)
        self._webview = WKWebView.alloc().initWithFrame_configuration_(rect, config)
        window = NSWindow.alloc().initWithContentRect_styleMask_backing_defer_(
            rect,
            _STYLE_TITLED | _STYLE_CLOSABLE | _STYLE_MINIATURIZABLE | _STYLE_RESIZABLE,
            NSBackingStoreBuffered,
            False,
        )
        window.setTitle_("CodeWithVoice Settings")
        window.setReleasedWhenClosed_(False)
        window.setMinSize_((640.0, 420.0))
        window.setContentView_(self._webview)
        window.center()
        self._window = window
        html = (resources.files("voicebar") / "ui" / "settings.html").read_text(encoding="utf-8")
        self._webview.loadHTMLString_baseURL_(html, None)

    def _js(self, source: str) -> None:
        self._webview.evaluateJavaScript_completionHandler_(source, None)

    def _on_message(self, body: str) -> None:
        try:
            message = json.loads(body)
            request_id = message["id"]
            method = str(message["method"])
            params = message.get("params") or {}
        except (ValueError, KeyError, TypeError) as e:
            print(f"[settings] bad message from the page: {e}", flush=True)
            return

        if method == "ready":
            self._loaded = True
            tab, self._pending_tab = self._pending_tab, None
            self._reply(request_id, {"tab": tab or "general"})
            return
        self._api.call(method, params, lambda result: self._reply(request_id, result))

    def _reply(self, request_id, result: dict) -> None:
        # json.dumps escapes every non-ASCII character, so the text is safe
        # to embed in a script. May be called from any thread.
        source = f"window.__cwvReply({json.dumps(request_id)}, {json.dumps(result)})"
        AppHelper.callAfter(self._js, source)
