"""Bounded DSL and cancellable playback, independent of GUI and HID capture."""
from contextlib import contextmanager
import ntpath
import os
import subprocess
import sys
import time
from urllib.parse import urlsplit

BUTTON_NAMES = ('left', 'right', 'middle', 'x1', 'x2')
MAX_REPEAT = 20
LAUNCH_ACTIONS = {'launch', 'script'}


def parse_extra(command, arg, parse_keys):
    if command in ('keydown', 'keyup'):
        keys = parse_keys(arg)
        if len(keys) != 1: raise ValueError('Key holds use one key per action.')
        return command, keys[0]
    if command in ('click', 'mousedown', 'mouseup'):
        button = arg.strip().lower()
        if button not in BUTTON_NAMES: raise ValueError('Mouse button: left, right, middle, x1 or x2.')
        return command, button
    if command in ('move', 'scroll'):
        parts = arg.split()
        if len(parts) != 2: raise ValueError('Enter two integers: x y (or horizontal vertical scroll).')
        values = tuple(map(int, parts))
        bound = 32767 if command == 'move' else 100
        if any(abs(n) > bound for n in values): raise ValueError(f'{command} coordinates must be between {-bound} and {bound}.')
        return command, values
    if command == 'repeat':
        n = int(arg)
        if not 2 <= n <= MAX_REPEAT: raise ValueError('Repeat count must be 2–20.')
        return command, n
    if command in LAUNCH_ACTIONS:
        value = arg.strip()
        if not value or any(ord(c)<32 for c in value): raise ValueError('Enter an absolute local file path or HTTP(S) URL.')
        if command == 'launch' and value.lower().startswith(('http://','https://')):
            url = urlsplit(value)
            if not url.hostname or url.username or url.password or any(c.isspace() for c in value): raise ValueError('Enter a valid HTTP(S) URL without credentials.')
            return command, value
        drive, tail = ntpath.splitdrive(value)
        if len(drive)!=2 or not drive[0].isalpha() or drive[1]!=':' or not tail.startswith(('\\','/')) or ':' in tail or '"' in value:
            raise ValueError('Use an absolute local drive path without quotation marks or arguments.')
        if command == 'script' and ntpath.splitext(value)[1].lower() not in ('.py','.ps1'):
            raise ValueError('Script must be a local .py or .ps1 file.')
        return command, value
    raise ValueError('Unknown action: '+command)


def script_python():
    if not getattr(sys, 'frozen', False):
        return sys.executable
    # A frozen FlowStudio.exe is not a Python interpreter. Require an explicit,
    # existing absolute path to an external Python installation or virtualenv.
    exe = os.environ.get('FLOW_PYTHON_EXE', '').strip()
    if (not ntpath.isabs(exe) or len(ntpath.splitdrive(exe)[0]) != 2
            or ntpath.splitdrive(exe)[0][1:] != ':'
            or ntpath.basename(exe).lower() != 'python.exe'
            or not os.path.isfile(exe)):
        raise RuntimeError('Set FLOW_PYTHON_EXE to the full path of an installed python.exe, then restart FLOW Studio.')
    return exe


@contextmanager
def external_dll_search():
    # PyInstaller adds its bundle to the process DLL search path. Clear that
    # override only during external program launch, then restore it.
    if os.name != 'nt' or not getattr(sys, 'frozen', False):
        yield
        return
    import ctypes
    from ctypes import wintypes
    fn = ctypes.WinDLL('kernel32', use_last_error=True).SetDllDirectoryW
    fn.argtypes = [wintypes.LPCWSTR]; fn.restype = wintypes.BOOL
    if not fn(None):
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        yield
    finally:
        if not fn(sys._MEIPASS):
            raise ctypes.WinError(ctypes.get_last_error())


def launch_local(kind, value):
    """Explicit user opt-in required by caller. No shell command strings or elevation."""
    if kind == 'launch' and value.lower().startswith(('https://','http://')):
        with external_dll_search(): os.startfile(value)
        return
    if not os.path.isfile(value): raise ValueError('Local file not found: '+value)
    if kind == 'launch':
        with external_dll_search(): os.startfile(value)
        return
    if value.lower().endswith('.py'):
        args = [script_python(), value]
    else:
        powershell = os.path.join(os.environ.get('SystemRoot', r'C:\Windows'), 'System32', 'WindowsPowerShell', 'v1.0', 'powershell.exe')
        args = [powershell, '-NoProfile', '-NonInteractive', '-File', value]
    with external_dll_search():
        subprocess.Popen(args, cwd=os.path.dirname(value), shell=False)


def play(steps, valid, keyboard, mouse_factory, cancel, allow_launch=False, launcher=launch_local, log=lambda _:None):
    """One complete macro. All owned key/button holds are released on every exit."""
    if any(k in LAUNCH_ACTIONS for k,_ in steps) and not allow_launch:
        raise RuntimeError('Application/script launching is disabled for this session.')
    held = []
    mouse = None
    def alive(): return not cancel.is_set() and valid()
    def pause(seconds):
        end = time.monotonic()+seconds
        while alive():
            left = end-time.monotonic()
            if left<=0: return True
            if cancel.wait(min(.025,left)): return False
        return False
    def acquire(controller,key):
        if (controller,key) not in held:
            controller.press(key); held.append((controller,key))
    def release(controller,key):
        if (controller,key) in held:
            controller.release(key); held.remove((controller,key))
    def cleanup():
        for controller,key in reversed(held[:]):
            try: release(controller,key)
            except Exception as exc: log('Input release warning: '+str(exc))
    repeat = steps[0][1] if steps and steps[0][0]=='repeat' else 1
    body = steps[1:] if steps and steps[0][0]=='repeat' else steps
    try:
        for _ in range(repeat):
            try:
                for kind,value in body:
                    if not alive(): return False
                    if kind=='wait':
                        if not pause(value/1000): return False
                    elif kind=='text':
                        for char in value:
                            if not alive(): return False
                            keyboard.type(char)
                    elif kind=='key':
                        owned=[]
                        try:
                            for key in value:
                                if not alive(): return False
                                if (keyboard,key) not in held:
                                    acquire(keyboard,key); owned.append(key)
                        finally:
                            for key in reversed(owned): release(keyboard,key)
                    elif kind=='keydown': acquire(keyboard,value)
                    elif kind=='keyup': release(keyboard,value)
                    elif kind in ('click','mousedown','mouseup','move','scroll'):
                        if mouse is None: mouse = mouse_factory()
                        if kind=='move': mouse.position = value
                        elif kind=='scroll': mouse.scroll(*value)
                        else:
                            button = mouse.button(value)
                            if kind=='mousedown': acquire(mouse,button)
                            elif kind=='mouseup': release(mouse,button)
                            elif (mouse,button) not in held:
                                acquire(mouse,button); release(mouse,button)
                    elif kind in LAUNCH_ACTIONS: launcher(kind,value)
                    else: raise ValueError('Unsupported action: '+kind)
            finally:
                cleanup()  # release unmatched holds before the next iteration
            if held: return False  # avoid repeating after failed release
        return alive()
    finally:
        cleanup()
