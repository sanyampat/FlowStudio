"""Opt-in downloader for one pinned upstream release; never bundles driver bytes.

Only the official installer is elevated, with a fixed /install argument. A
successful exit is not proof of a working kernel filter; reboot + probe required.
"""
import ctypes
import hashlib
import io
import json
import os
from pathlib import Path
import platform
import struct
import subprocess
import tempfile
import time
import urllib.request
from urllib.parse import urlsplit
import zipfile

from . import driver_setup as setup

DOWNLOAD_URL = 'https://github.com/oblitum/Interception/releases/download/v1.0.1/Interception.zip'
ARCHIVE_SHA256 = 'ad038963d6413055765128b0b931f6e765147c9916dba79e65d872b261f9af10'
INSTALLER_SHA256 = 'e137863a79da797f08e7a137280ff2a123809044a888fd75ce9c973198915abe'
ARCHIVE_SIZE = 389119
INSTALLER_SIZE = 470528
DLL_MEMBER = 'Interception/library/x64/interception.dll'
INSTALLER_MEMBER = 'Interception/command line installer/install-interception.exe'
PENDING_NAME = 'driver_reboot_pending.json'


def supported_host():
    return os.name == 'nt' and struct.calcsize('P') == 8 and platform.machine().upper() in ('AMD64', 'X86_64') and os.environ.get('PROCESSOR_ARCHITECTURE','').upper() != 'ARM64' and os.environ.get('PROCESSOR_ARCHITEW6432','').upper() != 'ARM64'


def allowed_url(url):
    p = urlsplit(url)
    return p.scheme == 'https' and p.hostname in ('github.com','release-assets.githubusercontent.com','objects.githubusercontent.com') and p.username is None and p.password is None and p.port in (None,443)


class ReleaseRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not allowed_url(newurl):
            raise ValueError('Unexpected driver download redirect. Use manual setup.')
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def checked_archive(data):
    if len(data) != ARCHIVE_SIZE or hashlib.sha256(data).hexdigest() != ARCHIVE_SHA256:
        raise ValueError('Official archive hash/size mismatch. Nothing installed; use manual setup.')
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        if z.namelist().count(DLL_MEMBER) != 1 or z.namelist().count(INSTALLER_MEMBER) != 1:
            raise ValueError('Unexpected archive contents.')
        if z.getinfo(DLL_MEMBER).file_size != setup.DLL_SIZE or z.getinfo(INSTALLER_MEMBER).file_size != INSTALLER_SIZE:
            raise ValueError('Unexpected driver member sizes.')
        dll = setup.verify_bytes(z.read(DLL_MEMBER))
        exe = z.read(INSTALLER_MEMBER)
    verify_installer(exe)
    return dll, exe


def verify_installer(exe):
    if len(exe) != INSTALLER_SIZE or hashlib.sha256(exe).hexdigest() != INSTALLER_SHA256:
        raise ValueError('Official driver installer hash mismatch. Nothing executed.')


def download_release():
    # No dynamic latest URL or arbitrary URL supplied by caller. Standard TLS
    # verification, bounded redirect count, bounded body and socket timeout.
    opener = urllib.request.build_opener(ReleaseRedirect())
    req = urllib.request.Request(DOWNLOAD_URL, headers={'User-Agent':'FLOW-Studio/1.0.2','Accept':'application/octet-stream'})
    with opener.open(req, timeout=15) as response:
        if not allowed_url(response.geturl()):
            raise ValueError('Unexpected download endpoint.')
        deadline=time.monotonic()+45
        data=bytearray()
        while len(data)<=ARCHIVE_SIZE:
            if time.monotonic()>deadline: raise TimeoutError('Driver download timed out.')
            chunk=response.read1(min(65536, ARCHIVE_SIZE+1-len(data)))
            if not chunk: break
            data.extend(chunk)
    return checked_archive(bytes(data))


def download_dll(data_dir):
    if not supported_host(): raise RuntimeError('Native Windows x64 required.')
    if setup.dll_ready(data_dir): return setup.external_dll(data_dir)
    dll, _ = download_release()
    (Path(data_dir)/'driver_setup.json').unlink(missing_ok=True)
    return setup.import_verified_bytes(dll, data_dir)


def service_state():
    """Conservative registry/file detection; never proof of driver readiness."""
    if not supported_host(): return 'unknown'
    import winreg
    present = []
    try:
        for name in ('keyboard','mouse'):
            try:
                with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, rf'SYSTEM\CurrentControlSet\Services\{name}', 0, winreg.KEY_READ|winreg.KEY_WOW64_64KEY):
                    present.append(True)
            except FileNotFoundError:
                present.append(False)
        if all(present): return 'registered'
        if any(present): return 'partial'
        # Stale class filter registration or driver files also block auto repair.
        for guid, name in (('{4D36E96B-E325-11CE-BFC1-08002BE10318}','keyboard'),('{4D36E96F-E325-11CE-BFC1-08002BE10318}','mouse')):
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, rf'SYSTEM\CurrentControlSet\Control\Class\{guid}', 0, winreg.KEY_READ|winreg.KEY_WOW64_64KEY) as key:
                for field in ('UpperFilters','LowerFilters'):
                    try: value, kind = winreg.QueryValueEx(key, field)
                    except FileNotFoundError: continue
                    values = value if isinstance(value,list) else [value]
                    if name in [str(v).casefold() for v in values]: return 'partial'
        root = Path(os.environ['SystemRoot'])/'System32'/'drivers'
        for name in ('keyboard.sys','mouse.sys'):
            try: (root/name).stat(); return 'partial'
            except FileNotFoundError: pass
        return 'missing'
    except (OSError,KeyError,ValueError): return 'unknown'


def boot_identity():
    """Windows CIM boot timestamp, not derived from wall-clock minus uptime."""
    if not supported_host(): return None
    try:
        ps = Path(os.environ['SystemRoot'])/'System32'/'WindowsPowerShell'/'v1.0'/'powershell.exe'
        command = "$ErrorActionPreference='Stop'; (Get-CimInstance -ClassName Win32_OperatingSystem).LastBootUpTime.ToUniversalTime().Ticks"
        result = subprocess.run([str(ps),'-NoLogo','-NoProfile','-NonInteractive','-Command',command], capture_output=True, text=True, timeout=8, creationflags=subprocess.CREATE_NO_WINDOW, check=True)
        value=result.stdout.strip()
        return value if value.isascii() and value.isdecimal() and len(value)==18 else None
    except (OSError,subprocess.SubprocessError,KeyError,ValueError): return None


def pending_path(data_dir=None):
    base = Path(data_dir) if data_dir is not None else Path(os.environ.get('LOCALAPPDATA',str(Path.home())))/'FlowStudio'
    return base/PENDING_NAME


def has_pending(data_dir=None):
    try: pending_path(data_dir).stat(); return True
    except FileNotFoundError: return False
    except OSError: return True


def pending_state(data_dir=None):
    try: obj=json.loads(pending_path(data_dir).read_text(encoding='utf-8'))
    except FileNotFoundError: return 'none'
    except (OSError,ValueError): return 'unknown'
    if not isinstance(obj,dict) or set(obj) != {'boot'} or not isinstance(obj['boot'],str) or not obj['boot'].isascii() or not obj['boot'].isdecimal() or len(obj['boot'])!=18: return 'unknown'
    current=boot_identity()
    if current is None: return 'unknown'
    return 'waiting' if obj['boot']==current else 'restarted'


class ElevationCancelled(Exception): pass


def run_elevated(exe_path):
    """Pin verified file open without write/delete sharing until child exits.

    No elevated FLOW process, shell command, arbitrary arguments or unattended
    reboot. The official command-line installer remains visible.
    """
    ole=ctypes.WinDLL('ole32')
    ole.CoInitializeEx.argtypes=[ctypes.c_void_p,ctypes.c_ulong]; ole.CoInitializeEx.restype=ctypes.c_long
    ole.CoUninitialize.argtypes=[]; ole.CoUninitialize.restype=None
    hr=ole.CoInitializeEx(None,2) # STA for ShellExecuteEx in worker thread
    if hr not in (0,1): raise RuntimeError('Unable to initialize installer launch.')
    try: return _run_elevated(exe_path)
    finally: ole.CoUninitialize()


def _run_elevated(exe_path):
    from ctypes import wintypes as w
    import msvcrt
    k=ctypes.WinDLL('kernel32',use_last_error=True)
    shell=ctypes.WinDLL('shell32',use_last_error=True)
    class SEI(ctypes.Structure):
        _fields_=[('cbSize',w.DWORD),('fMask',w.ULONG),('hwnd',w.HWND),('lpVerb',w.LPCWSTR),('lpFile',w.LPCWSTR),('lpParameters',w.LPCWSTR),('lpDirectory',w.LPCWSTR),('nShow',ctypes.c_int),('hInstApp',w.HINSTANCE),('lpIDList',ctypes.c_void_p),('lpClass',w.LPCWSTR),('hkeyClass',w.HKEY),('dwHotKey',w.DWORD),('hIcon',w.HANDLE),('hProcess',w.HANDLE)]
    k.CreateFileW.argtypes=[w.LPCWSTR,w.DWORD,w.DWORD,ctypes.c_void_p,w.DWORD,w.DWORD,w.HANDLE]; k.CreateFileW.restype=w.HANDLE
    k.CloseHandle.argtypes=[w.HANDLE]; k.CloseHandle.restype=w.BOOL
    k.WaitForSingleObject.argtypes=[w.HANDLE,w.DWORD]; k.WaitForSingleObject.restype=w.DWORD
    k.GetExitCodeProcess.argtypes=[w.HANDLE,ctypes.POINTER(w.DWORD)]; k.GetExitCodeProcess.restype=w.BOOL
    shell.ShellExecuteExW.argtypes=[ctypes.POINTER(SEI)]; shell.ShellExecuteExW.restype=w.BOOL
    path=Path(exe_path).resolve(strict=True)
    handle=k.CreateFileW(str(path),0x80000000,1,None,3,0x80,None)
    if handle in (None,ctypes.c_void_p(-1).value): raise ctypes.WinError(ctypes.get_last_error())
    try: fd=msvcrt.open_osfhandle(handle,os.O_RDONLY|os.O_BINARY)
    except Exception: k.CloseHandle(handle); raise
    with os.fdopen(fd,'rb') as stream:
        verify_installer(stream.read(INSTALLER_SIZE+1))
        info=SEI(); info.cbSize=ctypes.sizeof(info); info.fMask=0x40|0x100|0x400; info.lpVerb='runas'; info.lpFile=str(path); info.lpParameters='/install'; info.lpDirectory=str(path.parent); info.nShow=1
        if not shell.ShellExecuteExW(ctypes.byref(info)):
            err=ctypes.get_last_error()
            if err==1223: raise ElevationCancelled('Administrator approval cancelled.')
            raise ctypes.WinError(err)
        if not info.hProcess: raise RuntimeError('Installer process handle unavailable. Restart and verify before using FLOW.')
        try:
            # Do not kill a kernel installer or declare success on a timeout.
            if k.WaitForSingleObject(info.hProcess,0xffffffff)!=0: raise ctypes.WinError(ctypes.get_last_error())
            code=w.DWORD()
            if not k.GetExitCodeProcess(info.hProcess,ctypes.byref(code)): raise ctypes.WinError(ctypes.get_last_error())
            return code.value
        finally: k.CloseHandle(info.hProcess)


def install_missing_driver(data_dir):
    """Called only after explicit consent and failed read-only probe."""
    if not supported_host(): raise RuntimeError('Native Windows x64 required.')
    if has_pending(data_dir): raise RuntimeError('Previous installation requires restart and verification. Do not retry automatically.')
    if service_state()!='missing': raise RuntimeError('Driver already registered, partial or unknown. No installation attempted; see manual guide.')
    dll, exe=download_release()
    verify_installer(exe)
    # Recheck after network access; never replace or repair a detected install.
    if service_state()!='missing' or has_pending(data_dir): raise RuntimeError('Driver state changed. Recheck setup.')
    boot=boot_identity()
    if boot is None: raise RuntimeError('Cannot establish Windows boot identity. Use manual setup.')
    if not setup.dll_ready(data_dir): setup.import_verified_bytes(dll,data_dir)
    from app_settings import atomic_json
    marker=pending_path(data_dir)
    with tempfile.TemporaryDirectory(prefix='flow-interception-') as tmp:
        path=Path(tmp)/'install-interception.exe'
        with path.open('xb') as f: f.write(exe); f.flush(); os.fsync(f.fileno())
        if service_state()!='missing' or has_pending(data_dir): raise RuntimeError('Driver state changed. Recheck setup.')
        # Persist before UAC to fail closed even after crash or failed install.
        (Path(data_dir)/'driver_setup.json').unlink(missing_ok=True)
        atomic_json(marker,{'boot':boot})
        try: return run_elevated(path)
        except ElevationCancelled:
            marker.unlink(missing_ok=True)
            raise
