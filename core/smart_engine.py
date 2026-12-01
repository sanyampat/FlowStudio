"""Extend v0.5.2 dispatch without changing driver capture or manual playback."""
import ctypes
import os
import queue
import time
from pynput import keyboard
from .engine import Engine, parse_macro
from .app_profiles import ProfilePolicy, play_guarded


class SmartEngine(Engine):
    def __init__(self, log, foreground):
        super().__init__(log)
        self.foreground=foreground
        self.policy=None

    def configure(self, mapping):
        super().configure(mapping)
        self.policy=None

    def configure_auto(self, profiles, fallback, links):
        if self.running: raise RuntimeError('Stop the engine before changing application rules.')
        policy=ProfilePolicy(profiles,fallback,links,os.getpid(),parse_macro)
        self.policy=policy
        # The original capture loop creates the filter and router from these keys.
        self.mapping=policy.union

    def enqueue(self, name):
        if self.policy is None: return super().enqueue(name)
        if not self.enabled or not self.ready or self.cancel.is_set(): return False
        try:
            focus=self.foreground.snapshot()
            selected=self.policy.resolve(focus,name)
            if selected is None: return False
            profile,steps=selected
            if self.foreground.identity()!=focus.identity: return False
            self.jobs.put_nowait((name,profile,steps,focus.identity))
            return True
        except Exception:
            # Cannot identify focus / queue full: preserve the original input.
            return False

    def worker(self):
        if self.policy is None: return super().worker()
        try:
            controller=keyboard.Controller(); state=ctypes.windll.user32.GetAsyncKeyState
            mods=(0x10,0x11,0x12,0x5B,0x5C)
            while not self.cancel.is_set():
                try: name,profile,steps,target=self.jobs.get(timeout=.1)
                except queue.Empty: continue
                try:
                    def valid(): return self.foreground.identity()==target
                    deadline=time.monotonic()+2
                    while any(state(v)&0x8000 for v in mods) and time.monotonic()<deadline and valid() and not self.cancel.wait(.02): pass
                    if self.cancel.is_set(): break
                    if not valid(): self.log('Macro cancelled: foreground window changed.'); continue
                    if any(state(v)&0x8000 for v in mods): self.log('Macro skipped: keyboard modifier held.'); continue
                    if play_guarded(steps,valid,controller,self.cancel): self.log(f'Macro: {name} [{profile}]')
                    elif not self.cancel.is_set(): self.log('Macro cancelled: foreground window changed.')
                except Exception as exc: self.log('Macro error: '+str(exc))
        except Exception as exc:
            self.log('Macro worker stopped: '+str(exc)); self.cancel.set(); self.enabled=False
