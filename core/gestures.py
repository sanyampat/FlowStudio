"""Opt-in, per-profile button gesture rules and deterministic mouse routing."""
import json, os, tempfile, threading
from dataclasses import dataclass, replace
from pathlib import Path
from .input_policy import Mouse, BUTTONS, Router

CONTROLS = ('Side X1','Side X2','Middle click')
DIRECTIONS = ('Move left','Move right','Move up','Move down')
MODES = ('Long press','Double press','Hold to repeat',*DIRECTIONS)
PAIRS = tuple(a+' + '+b for i,a in enumerate(CONTROLS) for b in CONTROLS[i+1:])
BITS = {name:(down,up) for down,up,name in BUTTONS}
DEFAULTS = {'hold_ms':500,'double_ms':250,'chord_ms':180,'distance':180}
LIMITS = {'hold_ms':(200,2000),'double_ms':(100,700),'chord_ms':(50,500),'distance':(40,2000)}

def rule_key(control, mode):
    if mode=='Combination' and control in PAIRS: return control+' | '+mode
    if control in CONTROLS and mode in MODES: return control+' | '+mode
    raise ValueError('Unsupported control or gesture.')

def validate(settings,rules,parser):
    if not isinstance(settings,dict) or set(settings)!=set(DEFAULTS): raise ValueError('Invalid gesture settings.')
    for k,(lo,hi) in LIMITS.items():
        v=settings[k]
        if type(v) is not int or not lo<=v<=hi: raise ValueError(f'{k} must be {lo}–{hi}.')
    if not isinstance(rules,dict): raise ValueError('Invalid gesture profiles.')
    clean={}
    for profile,entries in rules.items():
        if not isinstance(profile,str) or not profile or not isinstance(entries,dict): raise ValueError('Invalid gesture profile.')
        clean[profile]={}
        for key,script in entries.items():
            if not isinstance(key,str) or ' | ' not in key: raise ValueError('Invalid gesture rule.')
            control,mode=key.split(' | ',1); rule_key(control,mode)
            if not isinstance(script,str) or not script.strip() or len(script)>50000: raise ValueError('Enter a valid nonempty macro.')
            steps=parser(script)
            if not steps: raise ValueError('Enter a valid nonempty macro.')
            if mode=='Hold to repeat' and any(k in ('launch','script') for k,_ in steps):
                raise ValueError('Hold-to-repeat cannot launch applications or scripts.')
            clean[profile][key]=script
        for key in entries:
            control,mode=key.split(' | ',1)
            if mode=='Hold to repeat' and any(other!=key and control in other.split(' | ',1)[0].split(' + ') for other in entries):
                raise ValueError('Hold-to-repeat must be the only gesture on its button. Single-tap mappings are still supported.')
    return dict(settings),clean

class GestureStore:
    def __init__(self,path,parser):
        self.path=Path(path); self.parser=parser; self.settings=dict(DEFAULTS); self.rules={}
        if self.path.exists():
            data=json.loads(self.path.read_text(encoding='utf-8'))
            if not isinstance(data,dict) or data.get('version')!=1: raise ValueError('Invalid gestures file.')
            self.settings,self.rules=validate(data.get('settings'),data.get('rules'),parser)
    def save(self,settings,rules):
        settings,rules=validate(settings,rules,self.parser)
        self.path.parent.mkdir(parents=True,exist_ok=True); tmp=None
        try:
            with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',dir=self.path.parent,delete=False) as f:
                tmp=Path(f.name); json.dump({'version':1,'settings':settings,'rules':rules},f,indent=2,ensure_ascii=False); f.flush(); os.fsync(f.fileno())
            os.replace(tmp,self.path); self.settings,self.rules=settings,rules
        finally:
            if tmp is not None and tmp.exists(): tmp.unlink()

def involved(rules):
    return {b for key in rules for b in key.split(' | ')[0].split(' + ')}

def pair(a,b):
    return ' + '.join(c for c in CONTROLS if c in (a,b))

@dataclass
class Tap:
    context: object
    down: Mouse
    up: Mouse
    deadline: float

@dataclass
class Held:
    context: object
    rules: dict
    down: Mouse
    since: float
    first: object = None
    x: int = 0
    y: int = 0
    consumed: bool = False
    repeat_stop: object = None
    repeat_attempted: bool = False

class GestureRouter(Router):
    """Only opted-in buttons are buffered; movement and other controls pass through.
    context() -> (profile, foreground identity) or None; valid(context) checks focus.
    fire_gesture(context,key) returns True only if playback was queued.
    """
    def __init__(self,mapped,enqueue,settings,rules,context,valid,fire_gesture):
        super().__init__(mapped,enqueue)
        self.settings=settings; self.rules=rules; self.context=context; self.valid=valid; self.fire_gesture=fire_gesture
        self.start_repeat=None
        self.held={}; self.pending={}; self.possible=set().union(*(involved(r) for r in rules.values())) if rules else set()
    def single(self,tap):
        if not self.valid(tap.context): return []
        out=[]
        for event in (tap.down,tap.up):
            forwarded=super().mouse(event)
            if forwarded is not None: out.append(forwarded)
        return out
    def mouse_tick(self,now):
        out=[]
        for h in self.held.values():
            if (not h.consumed or (h.repeat_stop and not h.repeat_stop.is_set())) and not self.valid(h.context):
                if h.repeat_stop: h.repeat_stop.set()
                h.consumed=True; h.first=None
        for name,h in self.held.items():
            key=rule_key(name,'Hold to repeat')
            if self.start_repeat and not h.consumed and not h.repeat_attempted and key in h.rules and now-h.since>=self.settings['hold_ms']/1000:
                h.repeat_attempted=True; released=threading.Event()
                if self.start_repeat(h.context,key,released):
                    h.repeat_stop=released; h.consumed=True
        for name,tap in list(self.pending.items()):
            if not self.valid(tap.context): self.pending.pop(name)
            elif now>=tap.deadline:
                self.pending.pop(name); out+=self.single(tap)
        return out
    def direction(self,h):
        x,y=h.x,h.y; ax,ay=abs(x),abs(y); d=self.settings['distance']
        if ax>=d and ax>=1.25*ay: return 'Move right' if x>0 else 'Move left'
        if ay>=d and ay>=1.25*ax: return 'Move down' if y>0 else 'Move up'
        return None
    def mouse_events(self,m,now):
        out=self.mouse_tick(now); state=m.state
        # Only ordinary relative motion counts. Never suppress pointer movement.
        if not m.flags & ~0x8:
            for h in self.held.values():
                if not h.consumed:
                    h.x+=m.x; h.y+=m.y
        for down,up,name in BUTTONS:
            if name not in self.possible: continue
            if state&down:
                if name in self.held:
                    state&=~down
                elif name not in self.passed_mouse and name not in self.blocked_mouse:
                    ctx=self.context(); rules=self.rules.get(ctx[0],{}) if ctx else {}
                    if name in involved(rules):
                        state&=~down
                        first=self.pending.pop(name,None)
                        if first and first.context!=ctx: first=None
                        h=Held(ctx,rules,Mouse(down,information=m.information),now,first)
                        self.held[name]=h
                        for other,prior in self.held.items():
                            if other==name or prior.consumed or prior.context!=ctx or now-prior.since>self.settings['chord_ms']/1000: continue
                            key=rule_key(pair(name,other),'Combination')
                            if key in rules and self.valid(ctx):
                                for item in (prior,h):
                                    if item.first: out+=self.single(item.first); item.first=None
                                if self.fire_gesture(ctx,key):
                                    prior.consumed=h.consumed=True
                                    break
            if state&up and name in self.held:
                state&=~up; h=self.held.pop(name)
                if h.repeat_stop: h.repeat_stop.set()
                if h.consumed or not self.valid(h.context): continue
                tap=Tap(h.context,h.down,Mouse(up,information=m.information),now+self.settings['double_ms']/1000)
                direction=self.direction(h)
                long=now-h.since>=self.settings['hold_ms']/1000
                candidates=([direction] if direction else [])+(['Long press'] if long else [])
                special=next((rule_key(name,mode) for mode in candidates if rule_key(name,mode) in h.rules),None)
                if special:
                    if h.first: out+=self.single(h.first); h.first=None
                    if self.fire_gesture(h.context,special): continue
                double=rule_key(name,'Double press')
                if h.first:
                    if not long and double in h.rules and self.fire_gesture(h.context,double): continue
                    out+=self.single(h.first)
                if double in h.rules and not long and not special: self.pending[name]=tap
                else: out+=self.single(tap)
        if state or m.x or m.y or m.flags:
            forwarded=super().mouse(replace(m,state=state))
            if forwarded is not None: out.append(forwarded)
        return out
