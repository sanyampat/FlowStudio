"""Thin instrumentation layer over the validated radial engine."""
import queue
import os
import ctypes
import threading
import time
from .radial_engine import RadialEngine
from .advanced_engine import JobQueue
from .diagnostics import Metrics

class MeasuredQueue(JobQueue):
    def __init__(self,metrics):
        self.metrics=metrics; super().__init__()
    def _put(self,item):
        # Called under the queue lock, including the radial dispatch path.
        super()._put((time.perf_counter(),item)); self.metrics.inc('queued')
    def _get(self):
        token,(stamp,item)=super()._get()
        self.metrics.sample('queue_ms',time.perf_counter()-stamp); self.metrics.inc('dequeued')
        return token,item
    def put(self,*args,**kwargs):
        try: return super().put(*args,**kwargs)
        except queue.Full: self.metrics.inc('queue_full'); raise
    def cancel_all(self):
        with self.mutex:
            pending=len(self.queue); self.epoch.set(); self.epoch=threading.Event()
            self.unfinished_tasks-=pending; self.queue.clear(); self.not_full.notify_all()
            if not self.unfinished_tasks: self.all_tasks_done.notify_all()
        self.metrics.inc('cancelled_before_playback',pending)

class DiagnosticEngine(RadialEngine):
    def __init__(self,log,foreground):
        self.metrics=Metrics(); self.lifecycle_lock=threading.RLock(); super().__init__(log,foreground)
    def make_jobs(self): return MeasuredQueue(self.metrics)
    def start(self):
        with self.lifecycle_lock:
            if self.running: raise RuntimeError('Previous engine is still stopping.')
            self.jobs.cancel_all(); self.metrics.begin()
            try: super().start()
            except Exception:
                self.metrics.stop('start_error'); raise
    def restart_after_disconnect(self):
        with self.lifecycle_lock:
            if self.metrics.snapshot()['stop_reason'] not in ('receiver_missing','receiver_check_failed'):
                raise RuntimeError('Receiver recovery disarmed.')
            self.start()
    def request_stop(self,reason):
        # Do not join threads from the watchdog. Existing capture finally owns filter cleanup.
        with self.lifecycle_lock:
            self.metrics.stop(reason); self.enabled=False; self.ready=False; self.cancel.set()
            self.jobs.cancel_all(); self.radial_mailbox.close()
    def capture(self,*args):
        try: return super().capture(*args)
        finally: self.jobs.cancel_all()
    def stop(self):
        self.request_stop('manual'); super().stop()

class Watchdog:
    def __init__(self,engine,limit=5):
        self.engine=engine; self.limit=limit; self.done=threading.Event()
        self.thread=threading.Thread(target=self.run,daemon=True,name='FLOW watchdog'); self.thread.start()
    def run(self):
        while not self.done.wait(.05):
            # Emergency chord also disarms pending reconnect while no capture worker is alive.
            if os.name=='nt':
                try:
                    state=ctypes.windll.user32.GetAsyncKeyState
                    if all(state(v)&0x8000 for v in (0x11,0x12,0x7B)) and ((self.engine.running and not self.engine.cancel.is_set()) or self.engine.metrics.snapshot()['stop_reason'] in ('receiver_missing','receiver_check_failed')):
                        self.engine.request_stop('emergency'); self.engine.log('Emergency stop: Ctrl+Alt+F12.')
                except Exception: pass
            if not self.engine.running or self.engine.cancel.is_set(): continue
            stalled=self.engine.metrics.stalled(self.limit)
            if stalled:
                self.engine.request_stop('watchdog'); self.engine.metrics.inc('watchdog_stops')
                self.engine.log('Watchdog: stalled '+', '.join(stalled)+' worker; stop requested. Restart manually only after cleanup.')
    def close(self): self.done.set(); self.thread.join(timeout=1)
