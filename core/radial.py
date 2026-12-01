"""Radial settings, sector math and a thread-safe overlay mailbox. No GUI/OS dependencies."""
import json
import math
import os
import tempfile
import threading
from dataclasses import dataclass, replace
from pathlib import Path
from .gestures import CONTROLS, involved

SECTORS = ('N','NE','E','SE','S','SW','W','NW')
NAMES = ('North','North-east','East','South-east','South','South-west','West','North-west')
DEFAULT = {'button':'Side X2','hold_ms':450,'distance':150,'slots':{}}
MARKER = ' | Radial menu'  # internal capture marker, never stored as a regular gesture


def sector(x,y,distance):
    if math.hypot(x,y)<distance: return None
    return SECTORS[int((math.degrees(math.atan2(x,-y))+22.5)%360//45)]


def validate(profiles,parser):
    if not isinstance(profiles,dict): raise ValueError('Invalid radial profiles.')
    clean={}
    for name,rule in profiles.items():
        if not isinstance(name,str) or not name or not isinstance(rule,dict) or set(rule)!=set(DEFAULT):
            raise ValueError('Invalid radial configuration.')
        b=rule['button']; h=rule['hold_ms']; d=rule['distance']; slots=rule['slots']
        if b not in CONTROLS or type(h) is not int or not 200<=h<=2000 or type(d) is not int or not 40<=d<=2000 or not isinstance(slots,dict):
            raise ValueError('Invalid radial button, hold threshold or distance.')
        entries={}
        for key,value in slots.items():
            if key not in SECTORS or not isinstance(value,dict) or set(value)!={'label','script'}: raise ValueError('Invalid radial slot.')
            label=value['label']; script=value['script']
            if not isinstance(label,str) or not label.strip() or len(label)>48 or any(ord(c)<32 for c in label): raise ValueError('Slot label must be 1–48 characters.')
            if not isinstance(script,str) or not script.strip() or len(script)>50000 or not parser(script): raise ValueError('Enter a valid nonempty macro.')
            entries[key]={'label':label.strip(),'script':script}
        if entries: clean[name]={'button':b,'hold_ms':h,'distance':d,'slots':entries}
    return clean


def check_conflicts(radial, gestures):
    for name,rule in radial.items():
        if rule['button'] in involved(gestures.get(name,{})):
            raise ValueError(f'{name}: {rule["button"]} already has an advanced gesture. Choose another radial button or remove that gesture.')


class RadialStore:
    def __init__(self,path,parser):
        self.path=Path(path); self.parser=parser; self.profiles={}
        if self.path.exists():
            data=json.loads(self.path.read_text(encoding='utf-8'))
            if not isinstance(data,dict) or data.get('version')!=1: raise ValueError('Invalid radial settings file.')
            self.profiles=validate(data.get('profiles'),parser)
    def save(self,profiles):
        clean=validate(profiles,self.parser); self.path.parent.mkdir(parents=True,exist_ok=True); tmp=None
        try:
            with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',dir=self.path.parent,delete=False) as f:
                tmp=Path(f.name); json.dump({'version':1,'profiles':clean},f,indent=2,ensure_ascii=False); f.flush(); os.fsync(f.fileno())
            os.replace(tmp,self.path); self.profiles=clean
        finally:
            if tmp is not None and tmp.exists(): tmp.unlink()


@dataclass(frozen=True)
class View:
    serial: int
    profile: str
    labels: tuple
    selected: object = None
    presented: bool = False


class Mailbox:
    """Only latest UI state retained. A GUI acknowledgment is required before selection."""
    def __init__(self): self.lock=threading.Lock(); self.serial=0; self.view=None
    def open(self,profile,slots):
        with self.lock:
            self.serial+=1; self.view=View(self.serial,profile,tuple((s,v['label']) for s,v in slots.items())); return self.serial
    def read(self):
        with self.lock: return self.view
    def select(self,serial,selected):
        with self.lock:
            if self.view and self.view.serial==serial: self.view=replace(self.view,selected=selected)
    def presented(self,serial):
        with self.lock:
            if self.view and self.view.serial==serial: self.view=replace(self.view,presented=True)
    def close(self,serial=None):
        with self.lock:
            if serial is None or (self.view and self.view.serial==serial): self.view=None
