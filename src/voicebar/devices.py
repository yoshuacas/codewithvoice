"""Read the live audio-device list straight from CoreAudio.

PortAudio (sounddevice) snapshots devices once at Pa_Initialize, so it can't
tell us when its own view has gone stale. These two property reads can: they
are cheap (well under a millisecond once the library is loaded), need no
permissions, and involve no callbacks or extra dependencies (ctypes only).
"""

from __future__ import annotations

import ctypes
import ctypes.util
import struct

_SYSTEM_OBJECT = 1  # kAudioObjectSystemObject


def _fourcc(code: str) -> int:
    return struct.unpack(">I", code.encode("ascii"))[0]


class _PropertyAddress(ctypes.Structure):
    _fields_ = [
        ("selector", ctypes.c_uint32),
        ("scope", ctypes.c_uint32),
        ("element", ctypes.c_uint32),
    ]


_DEVICES = _fourcc("dev#")  # kAudioHardwarePropertyDevices
_DEFAULT_INPUT = _fourcc("dIn ")  # kAudioHardwarePropertyDefaultInputDevice
_SCOPE_GLOBAL = _fourcc("glob")

_lib = None


def _coreaudio():
    global _lib
    if _lib is None:
        _lib = ctypes.CDLL(ctypes.util.find_library("CoreAudio"))
    return _lib


def _read_u32s(selector: int) -> tuple[int, ...]:
    lib = _coreaudio()
    addr = _PropertyAddress(selector, _SCOPE_GLOBAL, 0)
    size = ctypes.c_uint32(0)
    err = lib.AudioObjectGetPropertyDataSize(
        _SYSTEM_OBJECT, ctypes.byref(addr), 0, None, ctypes.byref(size)
    )
    if err:
        raise OSError(f"AudioObjectGetPropertyDataSize failed: {err}")
    buf = (ctypes.c_uint32 * (size.value // 4))()
    err = lib.AudioObjectGetPropertyData(
        _SYSTEM_OBJECT, ctypes.byref(addr), 0, None, ctypes.byref(size), buf
    )
    if err:
        raise OSError(f"AudioObjectGetPropertyData failed: {err}")
    return tuple(buf)


def signature() -> tuple | None:
    """(sorted device IDs, default input ID) as CoreAudio sees them right now.

    Two signatures differ exactly when a device was added or removed, or the
    default input changed — the events that leave PortAudio's snapshot stale.
    None if CoreAudio can't be read (never treated as a change).
    """
    try:
        return (tuple(sorted(_read_u32s(_DEVICES))), _read_u32s(_DEFAULT_INPUT))
    except Exception:  # noqa: BLE001
        return None
