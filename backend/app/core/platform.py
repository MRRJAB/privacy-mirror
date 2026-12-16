"""Operating-system tuning.

Windows 11 applies EcoQoS power throttling to background processes. On hybrid CPUs that pins the OCR to
efficiency cores: measured 9-12 s instead of 1.7 s for the same 1600x900 image. A local server is always in the
background (the browser is the foreground window), so we opt this process - and only this one - out.
"""

from __future__ import annotations

import ctypes
import logging
import sys

log = logging.getLogger("privacy_mirror.platform")


def disable_power_throttling() -> bool:
    if sys.platform != "win32":
        return False
    from ctypes import wintypes

    class PowerThrottlingState(ctypes.Structure):
        _fields_ = [("Version", wintypes.ULONG), ("ControlMask", wintypes.ULONG), ("StateMask", wintypes.ULONG)]

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.GetCurrentProcess.restype = wintypes.HANDLE
    kernel32.SetProcessInformation.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
    state = PowerThrottlingState(1, 1, 0)  # control EXECUTION_SPEED, and switch it off
    process_power_throttling = 4
    ok = kernel32.SetProcessInformation(
        kernel32.GetCurrentProcess(), process_power_throttling, ctypes.byref(state), ctypes.sizeof(state)
    )
    if not ok:
        log.warning("could not disable power throttling (error %s); analysis may be slow", ctypes.get_last_error())
    return bool(ok)
