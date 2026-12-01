"""Read only the foreground executable. No titles or input history collected."""
import ctypes as C
from ctypes import wintypes as W
from .app_profiles import Focus


class Foreground:
    def __init__(self):
        u=C.WinDLL('user32',use_last_error=True)
        k=C.WinDLL('kernel32',use_last_error=True)
        self.window=u.GetForegroundWindow
        self.window.argtypes=[]; self.window.restype=W.HWND
        self.pid=u.GetWindowThreadProcessId
        self.pid.argtypes=[W.HWND,C.POINTER(W.DWORD)]; self.pid.restype=W.DWORD
        self.open=k.OpenProcess
        self.open.argtypes=[W.DWORD,W.BOOL,W.DWORD]; self.open.restype=W.HANDLE
        self.path=k.QueryFullProcessImageNameW
        self.path.argtypes=[W.HANDLE,W.DWORD,W.LPWSTR,C.POINTER(W.DWORD)]; self.path.restype=W.BOOL
        self.close=k.CloseHandle
        self.close.argtypes=[W.HANDLE]; self.close.restype=W.BOOL

    def identity(self):
        hwnd=self.window()
        if not hwnd: return None
        pid=W.DWORD()
        if not self.pid(hwnd,C.byref(pid)) or not pid.value: return None
        return (int(hwnd),int(pid.value))

    def snapshot(self):
        before=self.identity()
        if before is None: return None
        hwnd,pid=before
        handle=self.open(0x1000,False,pid) # PROCESS_QUERY_LIMITED_INFORMATION
        if not handle: return None
        try:
            size=W.DWORD(32768); buf=C.create_unicode_buffer(size.value)
            if not self.path(handle,0,buf,C.byref(size)): return None
            path=buf.value
        finally: self.close(handle)
        if self.identity()!=before or not path: return None
        return Focus(hwnd,pid,path)
