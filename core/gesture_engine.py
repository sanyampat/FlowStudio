"""Gesture extension to the existing smart engine. No new driver or hooks."""
import os, queue, ctypes, time
from pynput import keyboard
from .app_profiles import play_guarded
from .smart_engine import SmartEngine
from .engine import parse_macro
from .gestures import GestureRouter, involved, DIRECTIONS, validate

class GestureEngine(SmartEngine):
    def __init__(self,log,foreground):
        super().__init__(log,foreground); self.gesture_rules={}; self.gesture_steps={}; self.manual_profile=None; self.gesture_settings={}
    def configure(self,mapping):
        super().configure(mapping); self.gesture_rules={}; self.gesture_steps={}
    def configure_auto(self,profiles,fallback,links):
        super().configure_auto(profiles,fallback,links); self.gesture_rules={}; self.gesture_steps={}
    def configure_gestures(self,profile,settings,rules):
        if self.running: raise RuntimeError('Stop engine before changing gestures.')
        settings,rules=validate(settings,rules,parse_macro)
        self.manual_profile=profile; self.gesture_settings=settings
        names=set(self.policy.profiles) if self.policy is not None else {profile}
        self.gesture_rules={n:dict(r) for n,r in rules.items() if n in names and r}
        self.gesture_steps={n:{k:parse_macro(s) for k,s in r.items()} for n,r in self.gesture_rules.items()}
        # Empty placeholder marks a control for capture, not for single-tap macro execution.
        self.mapping=dict(self.mapping)
        for r in self.gesture_rules.values():
            for name in involved(r): self.mapping.setdefault(name,[])
    def enqueue(self,name):
        if self.policy is None and not self.mapping.get(name): return False
        return super().enqueue(name)
    def context(self):
        try:
            f=self.foreground.snapshot()
            if not f or f.pid==os.getpid() or self.foreground.identity()!=f.identity: return None
            profile=self.policy.choose(f) if self.policy is not None else self.manual_profile
            return (profile,f.identity) if profile is not None else None
        except Exception: return None
    def valid_context(self,ctx):
        try: return self.enabled and self.ready and not self.cancel.is_set() and self.foreground.identity()==ctx[1]
        except Exception: return False
    def fire_gesture(self,ctx,key):
        if not self.valid_context(ctx): return False
        profile,target=ctx; steps=self.gesture_steps.get(profile,{}).get(key)
        if not steps: return False
        try:
            if self.policy is None: self.jobs.put_nowait((key,steps,target))
            else: self.jobs.put_nowait((key,profile,steps,target))
            return True
        except queue.Full: return False
    def make_router(self):
        if not self.gesture_rules: return super().make_router()
        return GestureRouter(self.mapping,self.enqueue,self.gesture_settings,self.gesture_rules,self.context,self.valid_context,self.fire_gesture)
    def extra_mouse_mask(self):
        return 0x1000 if any(k.split(' | ')[1] in DIRECTIONS for r in self.gesture_rules.values() for k in r) else 0
    def route_mouse(self,router,event,now):
        if isinstance(router,GestureRouter): return router.mouse_events(event,now)
        return super().route_mouse(router,event,now)
    def tick_mouse(self,router,now):
        if isinstance(router,GestureRouter): return router.mouse_tick(now)
        return super().tick_mouse(router,now)

    def worker(self):
        if self.policy is not None or not self.gesture_rules: return super().worker()
        try:
            controller=keyboard.Controller(); state=ctypes.windll.user32.GetAsyncKeyState
            mods=(0x10,0x11,0x12,0x5B,0x5C)
            while not self.cancel.is_set():
                try: job=self.jobs.get(timeout=.1)
                except queue.Empty: continue
                name,steps=job[:2]; target=job[2] if len(job)==3 else None
                try:
                    def valid(): return target is None or self.foreground.identity()==target
                    deadline=time.monotonic()+2
                    while any(state(v)&0x8000 for v in mods) and time.monotonic()<deadline and valid() and not self.cancel.wait(.02): pass
                    if self.cancel.is_set(): break
                    if not valid(): self.log('Gesture cancelled: foreground window changed.'); continue
                    if any(state(v)&0x8000 for v in mods): self.log('Macro skipped: keyboard modifier held.'); continue
                    if play_guarded(steps,valid,controller,self.cancel): self.log('Macro: '+name)
                    elif not self.cancel.is_set(): self.log('Gesture cancelled: foreground window changed.')
                except Exception as exc: self.log('Macro error: '+str(exc))
        except Exception as exc:
            self.log('Macro worker stopped: '+str(exc)); self.cancel.set(); self.enabled=False
