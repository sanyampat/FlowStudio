"""Application rules, persistence and routing policy; no Windows dependencies."""
import json
import ntpath
import os
import tempfile
from dataclasses import dataclass
from pathlib import Path


def exe_key(value):
    if not isinstance(value, str):
        raise ValueError('Enter an executable name, such as Code.exe.')
    value = value.strip().strip('"')
    name = ntpath.basename(value).casefold()
    if not name.endswith('.exe') or len(name) <= 4 or any(c in name for c in '<>:"/\\|?*') or any(ord(c)<32 for c in name):
        raise ValueError('Enter a valid executable name, such as Code.exe.')
    return name


@dataclass(frozen=True)
class Focus:
    hwnd: int
    pid: int
    exe: str

    @property
    def identity(self):
        return (self.hwnd, self.pid)


class Rules:
    def __init__(self, path, profiles):
        self.path = Path(path)
        self.fallback = 'Default' if 'Default' in profiles else None
        self.links = {}
        if self.path.exists():
            obj = json.loads(self.path.read_text(encoding='utf-8'))
            if not isinstance(obj, dict) or obj.get('version') != 1 or not isinstance(obj.get('rules'), dict) or 'fallback' not in obj:
                raise ValueError('Invalid app profile settings.')
            self.fallback, self.links = self.validate(obj['fallback'], obj['rules'], profiles)

    @staticmethod
    def validate(fallback, links, profiles):
        if fallback is not None and (not isinstance(fallback,str) or fallback not in profiles):
            raise ValueError('Fallback refers to a missing profile.')
        clean = {}
        for raw, profile in links.items():
            name = exe_key(raw)
            if name in clean or not isinstance(profile,str) or profile not in profiles:
                raise ValueError('Duplicate executable or missing profile: ' + name)
            clean[name] = profile
        return fallback, clean

    def save(self, fallback, links, profiles):
        fallback, links = self.validate(fallback, links, profiles)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = None
        try:
            with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=self.path.parent, delete=False) as f:
                tmp = Path(f.name)
                json.dump({'version':1,'fallback':fallback,'rules':links},f,indent=2,ensure_ascii=False)
                f.flush(); os.fsync(f.fileno())
            os.replace(tmp, self.path)
            self.fallback, self.links = fallback, links
        finally:
            if tmp is not None and tmp.exists(): tmp.unlink()


class ProfilePolicy:
    """Immutable-by-convention runtime snapshot. Blank mappings pass through."""
    def __init__(self, profiles, fallback, links, own_pid, parser):
        self.fallback,self.links = Rules.validate(fallback, links, profiles)
        self.own_pid = own_pid
        names = set(self.links.values())
        if fallback is not None: names.add(fallback)
        self.profiles = {name:{key:parser(value) for key,value in profiles[name].items() if value.strip()} for name in names}
        self.union = {key:steps for mapping in self.profiles.values() for key,steps in mapping.items()}

    def choose(self, focus):
        if focus is None or not focus.hwnd or focus.pid == self.own_pid or not focus.exe:
            return None
        try: name = exe_key(focus.exe)
        except ValueError: return None
        return self.links.get(name, self.fallback)

    def resolve(self, focus, trigger):
        name = self.choose(focus)
        if name is None: return None
        steps = self.profiles[name].get(trigger)
        return (name, steps) if steps else None


def play_guarded(steps, valid, controller, cancel):
    """Check target before each step and during delays; release injected keys."""
    for kind,value in steps:
        if cancel.is_set() or not valid(): return False
        if kind=='wait':
            remaining=value/1000
            while remaining>0:
                duration=min(.05,remaining)
                if cancel.wait(duration) or not valid(): return False
                remaining-=duration
        elif kind=='text':
            for char in value:
                if cancel.is_set() or not valid(): return False
                controller.type(char)
        else:
            pressed=[]
            try:
                for key in value:
                    if cancel.is_set() or not valid(): return False
                    controller.press(key); pressed.append(key)
            finally:
                for key in reversed(pressed): controller.release(key)
    return not cancel.is_set()
