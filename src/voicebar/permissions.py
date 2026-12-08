"""The three macOS permissions the app needs, and how to open their panes."""

from __future__ import annotations

import subprocess

_PANES = {
    "microphone": "Privacy_Microphone",
    "accessibility": "Privacy_Accessibility",
    "input_monitoring": "Privacy_ListenEvent",
}
_MIC_STATES = {0: "not_determined", 1: "denied", 2: "denied", 3: "granted"}


def _microphone() -> str:
    try:
        import objc

        objc.loadBundle(
            "AVFoundation",
            {},
            bundle_path="/System/Library/Frameworks/AVFoundation.framework",
        )
        device = objc.lookUpClass("AVCaptureDevice")
        # "soun" is AVMediaTypeAudio.
        return _MIC_STATES.get(int(device.authorizationStatusForMediaType_("soun")), "unknown")
    except Exception:  # noqa: BLE001
        return "unknown"


def status() -> dict[str, str]:
    """"granted", "denied", "not_determined", or "unknown" for each of
    microphone, accessibility, and input_monitoring."""
    out = {"microphone": _microphone()}
    try:
        import HIServices

        out["accessibility"] = "granted" if HIServices.AXIsProcessTrusted() else "denied"
    except Exception:  # noqa: BLE001
        out["accessibility"] = "unknown"
    try:
        import Quartz

        out["input_monitoring"] = "granted" if Quartz.CGPreflightListenEventAccess() else "denied"
    except Exception:  # noqa: BLE001
        out["input_monitoring"] = "unknown"
    return out


def open_pane(name: str) -> None:
    """Open System Settings at the Privacy pane for `name`."""
    pane = _PANES[name]
    subprocess.Popen(
        ["/usr/bin/open", f"x-apple.systempreferences:com.apple.preference.security?{pane}"]
    )
