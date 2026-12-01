"""Advanced playback layer. Inherits the existing device-specific capture loop."""
import ctypes
import queue
import threading
import time
from dataclasses import dataclass
from .advanced_macro import play, LAUNCH_ACTIONS
from .gesture_engine import GestureEngine
from .gestures import GestureRouter


class JobQueue(queue.Queue):
    def __init__(self):
        super().__init__(32); self.epoch=threading.Event()
    def _put(self, item):
        super()._put((self.epoch,item))
    def cancel_all(self):
        with self.mutex:
            self.epoch.set(); self.epoch=threading.Event()
            self.unfinished_tasks-=len(self.queue); self.queue.clear()
            self.not_full.notify_all()
            if not self.unfinished_tasks: self.all_tasks_done.notify_all()


class CombinedCancel:
    def __init__(self,*events): self.events=events
    def is_set(self): return any(e.is_set() for e in self.events)
    def wait(self,seconds):
        end=time.monotonic()+seconds
        while not self.is_set():
            left=end-time.monotonic()
            if left<=0: return False
            self.events[0].wait(min(left,.025))
        return True


@dataclass
class HoldJob:
    name: str
    steps: list
    target: object
    released: threading.Event
    deadline: float


class MouseController:
    def __init__(self):
        from pynput import mouse
        self.controller=mouse.Controller(); self.buttons=mouse.Button
    def button(self,name): return getattr(self.buttons,name)
    def press(self,b): self.controller.press(b)
    def release(self,b): self.controller.release(b)
    def scroll(self,x,y): self.controller.scroll(x,y)
    @property
    def position(self): return self.controller.position
    @position.setter
    def position(self,v): self.controller.position=v


class AdvancedEngine(GestureEngine):
    def __init__(self,log,foreground):
        super().__init__(log,foreground); self.allow_launch=False
    def make_jobs(self): return JobQueue()
    def cancel_macros(self):
        self.jobs.cancel_all(); self.log('Running and queued macros cancelled.')
    def make_router(self):
        router=super().make_router()
        if isinstance(router,GestureRouter): router.start_repeat=self.start_repeat
        return router
    def start_repeat(self,ctx,key,released):
        if not self.valid_context(ctx): return False
        steps=self.gesture_steps.get(ctx[0],{}).get(key)
        if not steps or any(k in LAUNCH_ACTIONS for k,_ in steps): return False
        try:
            self.jobs.put_nowait(HoldJob(key,steps,ctx[1],released,time.monotonic()+30)); return True
        except queue.Full: return False
    def worker(self):
        diag=getattr(self,"metrics",None)
        try:
            from pynput import keyboard
            controller=keyboard.Controller(); state=ctypes.windll.user32.GetAsyncKeyState
            mods=(0x10,0x11,0x12,0x5B,0x5C)
            while not self.cancel.is_set():
                if diag: diag.beat("playback")
                try: token,job=self.jobs.get(timeout=.1)
                except queue.Empty: continue
                outcome="cancelled"; started=time.perf_counter()
                try:
                    hold=isinstance(job,HoldJob)
                    if hold:
                        name,steps,target=job.name,job.steps,job.target; profile=None
                        cancel=CombinedCancel(self.cancel,token,job.released)
                    elif len(job)==4:
                        name,profile,steps,target=job; cancel=CombinedCancel(self.cancel,token)
                    else:
                        name,steps=job[:2]; target=job[2] if len(job)==3 else None; profile=None; cancel=CombinedCancel(self.cancel,token)
                    def valid():
                        if diag: diag.beat("playback")
                        return (not hold or time.monotonic()<job.deadline) and (target is None or self.foreground.identity()==target)
                    deadline=time.monotonic()+2
                    while not cancel.is_set() and valid() and any(state(v)&0x8000 for v in mods) and time.monotonic()<deadline:
                        cancel.wait(.025)
                    if cancel.is_set() or not valid(): continue
                    if any(state(v)&0x8000 for v in mods):
                        outcome='skipped'; self.log('Macro skipped: keyboard modifier held.'); continue
                    while not cancel.is_set() and valid():
                        ok=play(steps,valid,controller,MouseController,cancel,self.allow_launch,log=self.log)
                        if diag: diag.inc("playback_success" if ok else "playback_cancelled")
                        if not hold:
                            outcome="completed" if ok else "cancelled"
                            if ok: self.log('Macro: '+name+(f' [{profile}]' if profile else ''))
                            elif not self.cancel.is_set(): self.log('Macro cancelled: '+name)
                            break
                        if not ok or cancel.wait(.1): break
                    if hold: self.log('Hold-to-repeat ended: '+name); outcome='hold_ended'
                except Exception as exc:
                    outcome='failed'; self.log('Macro error: '+str(exc))
                finally:
                    if diag: diag.inc('job_'+outcome); diag.sample('macro_ms',time.perf_counter()-started)
                    self.jobs.task_done()
        except Exception as exc:
            if diag: diag.stop('worker_error')
            self.log('Macro worker stopped: '+str(exc)); self.cancel.set(); self.enabled=False
