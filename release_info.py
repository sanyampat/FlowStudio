"""Release identity and native installer interlock (Windows only)."""
import ctypes
import os
from contextlib import contextmanager

VERSION = '1.0.1'
APP_ID = 'FlowStudio.XSSeries'
MUTEX_NAME = r'Local\FlowStudio.XSSeries.InstallGuard'

@contextmanager
def installer_guard():
    """Hold a named object while the app runs; Inno detects it before updates.

    The existing per-user QLockFile remains the single-instance authority.
    """
    if os.name != 'nt':
        yield
        return
    from ctypes import wintypes
    k = ctypes.WinDLL('kernel32', use_last_error=True)
    k.CreateMutexW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]
    k.CreateMutexW.restype = wintypes.HANDLE
    k.CloseHandle.argtypes = [wintypes.HANDLE]
    k.CloseHandle.restype = wintypes.BOOL
    handle = k.CreateMutexW(None, False, MUTEX_NAME)
    if not handle:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        yield
    finally:
        k.CloseHandle(handle)

def set_app_id():
    if os.name == 'nt':
        f = ctypes.WinDLL('shell32').SetCurrentProcessExplicitAppUserModelID
        f.argtypes = [ctypes.c_wchar_p]
        f.restype = ctypes.c_long
        f(APP_ID)

def first_frozen_launch(data_dir, frozen=None):
    """Block automatic activation on first launch of each packaged version.

    Failure to persist the marker is treated as first launch (fail closed).
    Existing preferences are never modified.
    """
    import sys
    from pathlib import Path
    from app_settings import atomic_json
    import json
    if frozen is None:
        frozen = bool(getattr(sys, 'frozen', False))
    if not frozen:
        return False
    marker = Path(data_dir) / 'installed_release.json'
    try:
        if json.loads(marker.read_text(encoding='utf-8')) == {'version': VERSION}:
            return False
    except (OSError, ValueError):
        pass
    try:
        atomic_json(marker, {'version': VERSION})
    except OSError:
        pass
    return True
