"""Persistent preferences and per-user startup. No device I/O."""
import json, os, sys, subprocess, tempfile
from pathlib import Path
from datetime import datetime, timezone, timedelta
from threading import Lock
from uuid import uuid4

DEFAULTS = dict(start_in_tray=False, close_to_tray=False, auto_engine=False,
                smart_profiles=False, gestures=False, live_dpi=False,
                manual_verification=False, pause_hotkey=False, auto_backup=True, auto_reconnect=False,
                active_profile='Default')
RUN_KEY = r'Software\Microsoft\Windows\CurrentVersion\Run'
RUN_NAME = 'FLOW Studio'
_BACKUP_LOCK = Lock()
_BACKUP_TIME_FORMAT = '%Y%m%d_%H%M%S_%f'

def normalize(value):
    if not isinstance(value, dict) or type(value.get('version')) is not int or value['version'] != 1:
        raise ValueError('Unsupported application settings format')
    result = DEFAULTS.copy()
    for k, default in DEFAULTS.items():
        if k in value:
            if type(value[k]) is not type(default): raise ValueError('Invalid preference: '+k)
            result[k] = value[k]
    return result

def load(path):
    return normalize(json.loads(path.read_text(encoding='utf-8'))) if path.exists() else DEFAULTS.copy()

def atomic_json(path, value):
    path = Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(dir=path.parent, prefix='.'+path.name+'.', suffix='.tmp')
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as f:
            json.dump(value,f,indent=2,ensure_ascii=True); f.flush(); os.fsync(f.fileno())
        os.replace(name,path)
    finally:
        if os.path.exists(name): os.unlink(name)

def save(path, prefs):
    value={'version':1,**prefs}; normalize(value); atomic_json(path,value)

def startup_command(executable=None, script=None, frozen=None):
    exe=Path(executable or sys.executable).resolve()
    if frozen is None: frozen=bool(getattr(sys,'frozen',False))
    if frozen: args=[str(exe),'--autostart']
    else:
        candidate=exe.with_name('pythonw.exe')
        if exe.name.lower()=='python.exe' and candidate.is_file(): exe=candidate
        args=[str(exe),str(Path(script or Path(__file__).with_name('main.py')).resolve()),'--autostart']
    command=subprocess.list2cmdline(args)
    if len(command)>260: raise ValueError('Startup command exceeds Windows Run entry limit; move FLOW Studio to a shorter path.')
    return command

def read_startup():
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,RUN_KEY) as key:
            return winreg.QueryValueEx(key,RUN_NAME)[0]
    except FileNotFoundError: return None

def write_startup(command):
    import winreg
    if command is None:
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,RUN_KEY,0,winreg.KEY_SET_VALUE) as key: winreg.DeleteValue(key,RUN_NAME)
        except FileNotFoundError: pass
    else:
        with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER,RUN_KEY,0,winreg.KEY_SET_VALUE) as key: winreg.SetValueEx(key,RUN_NAME,0,winreg.REG_SZ,command)

def validate_profiles(value, triggers, parser):
    if not isinstance(value,dict) or not value: raise ValueError('Expected a nonempty profile object')
    for name, mapping in value.items():
        if not isinstance(name,str) or not name.strip() or not isinstance(mapping,dict): raise ValueError('Invalid profile name or mapping')
        for control, script in mapping.items():
            if control not in triggers or not isinstance(script,str): raise ValueError('Invalid mapped control or script')
            parser(script)
    return value

def read_profiles(path,triggers,parser):
    if path.stat().st_size>5_000_000: raise ValueError('Profile file exceeds 5 MB')
    return validate_profiles(json.loads(path.read_text(encoding='utf-8-sig')),triggers,parser)

def backup_profiles(path, keep=10):
    path=Path(path)
    if not path.exists(): return None
    folder=path.parent/'backups'; folder.mkdir(parents=True,exist_ok=True)
    # Windows wall-clock timestamps may repeat across consecutive calls.
    # Keep the timestamp portion strictly increasing, including after restart.
    # The existing filename format and lexical recovery order remain compatible.
    with _BACKUP_LOCK:
        stamp=datetime.now(timezone.utc)
        for previous in sorted(folder.glob('profiles_*.json'),reverse=True):
            try:
                last=datetime.strptime(previous.name[9:31],_BACKUP_TIME_FORMAT).replace(tzinfo=timezone.utc)
            except ValueError:
                continue
            if stamp<=last: stamp=last+timedelta(microseconds=1)
            break
        name='profiles_'+stamp.strftime(_BACKUP_TIME_FORMAT)+'_'+uuid4().hex[:8]+'.json'
        dest=folder/name
        # Preserve original bytes, even if the existing file is malformed.
        with dest.open('xb') as f: f.write(path.read_bytes())
        for old in sorted(folder.glob('profiles_*.json'),reverse=True)[keep:]:
            try: old.unlink()
            except OSError: pass
        return dest
