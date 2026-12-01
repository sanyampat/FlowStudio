"""Bounded, thread-safe diagnostics. No input content or identifying paths persisted."""
from release_info import VERSION
import ctypes
import json
import logging
from logging.handlers import RotatingFileHandler
import os
from pathlib import Path
import threading
import time
from collections import Counter, deque
from datetime import datetime, timezone


def utc(): return datetime.now(timezone.utc).isoformat()

class Metrics:
    def __init__(self, clock=time.monotonic):
        self.clock=clock; self.lock=threading.Lock(); self.started=clock()
        self.session=0; self.engine_started=None; self.ended=None
        self.was_ready=False; self.reason=None; self.beats={}; self.counts=Counter()
        self.samples={k:deque(maxlen=512) for k in ('input_ms','queue_ms','macro_ms')}
        self.cpu_last=None; self.cpu=None; self.ram=None
    def begin(self):
        with self.lock:
            self.session+=1; self.engine_started=self.clock(); self.ended=None
            self.was_ready=False; self.reason=None; self.beats={k:self.clock() for k in ('capture','playback')}
    def ready(self):
        with self.lock: self.was_ready=True
    def beat(self, worker):
        with self.lock: self.beats[worker]=self.clock()
    def stop(self, reason):
        with self.lock:
            # A later receiver failure must never overwrite a safety or manual stop.
            if self.reason is None or (self.reason not in ('emergency','watchdog','worker_error') and reason in ('manual','emergency','watchdog','worker_error','shutdown')):
                self.reason=reason
            if self.ended is None: self.ended=self.clock()
    def inc(self, name, count=1):
        with self.lock: self.counts[name]+=count
    def sample(self, key, seconds):
        with self.lock: self.samples[key].append(max(0,seconds*1000))
    def stalled(self, limit=5):
        with self.lock:
            if self.engine_started is None or self.reason is not None: return []
            now=self.clock(); return [k for k,t in self.beats.items() if now-t>limit]
    def resources(self, wall=None, cpu=None, ram=None):
        wall=self.clock() if wall is None else wall; cpu=time.process_time() if cpu is None else cpu
        with self.lock:
            if self.cpu_last is not None:
                w,c=self.cpu_last
                if wall>w: self.cpu=max(0,(cpu-c)/(wall-w)*100) # 100% = one logical core
            self.cpu_last=(wall,cpu); self.ram=ram
    def snapshot(self):
        with self.lock:
            now=self.clock(); samples={}
            for name,seq in self.samples.items():
                a=sorted(seq); n=len(a)
                samples[name]={'n':n,'median':round((a[(n-1)//2]+a[n//2])/2,3) if n else None,'p95':round(a[max(0,(95*n+99)//100-1)],3) if n else None,'recent':list(seq)[-60:]}
            return {'session':self.session,'app_uptime_s':round(now-self.started,1),'engine_uptime_s':round((self.ended if self.ended is not None else now)-self.engine_started,1) if self.engine_started is not None else 0,'was_ready':self.was_ready,'stop_reason':self.reason,'worker_age_s':{k:round(now-v,2) for k,v in self.beats.items()},'counts':dict(self.counts),'samples':samples,'cpu_one_core_percent':self.cpu,'working_set_bytes':self.ram}


def working_set():
    if os.name!='nt': return None
    class PMC(ctypes.Structure):
        _fields_=[('cb',ctypes.c_ulong),('PageFaultCount',ctypes.c_ulong)]+[(name,ctypes.c_size_t) for name in ('PeakWorkingSetSize','WorkingSetSize','QuotaPeakPagedPoolUsage','QuotaPagedPoolUsage','QuotaPeakNonPagedPoolUsage','QuotaNonPagedPoolUsage','PagefileUsage','PeakPagefileUsage')]
    try:
        kernel=ctypes.windll.kernel32; get=kernel.GetCurrentProcess; get.restype=ctypes.c_void_p
        fn=ctypes.windll.psapi.GetProcessMemoryInfo; fn.argtypes=[ctypes.c_void_p,ctypes.POINTER(PMC),ctypes.c_ulong]; fn.restype=ctypes.c_int
        p=PMC(); p.cb=ctypes.sizeof(p)
        return int(p.WorkingSetSize) if fn(get(),ctypes.byref(p),p.cb) else None
    except Exception: return None

class ReconnectPolicy:
    """At most one recovery attempt per observed disconnect; explicit stops disarm."""
    def __init__(self): self.disarm()
    def disarm(self): self.armed=False; self.missing=False; self.good=0
    def arm(self): self.armed=True; self.missing=False; self.good=0
    def observe(self, present, running, was_ready, reason, permitted):
        if not permitted or reason not in (None,'receiver_missing','receiver_check_failed'):
            self.disarm(); return False
        if not self.armed: return False
        if present is False:
            if was_ready: self.missing=True
            self.good=0; return False
        if present is not True or running or not self.missing or not was_ready or reason not in ('receiver_missing','receiver_check_failed'):
            self.good=0; return False
        self.good+=1
        if self.good<2: return False
        self.disarm(); return True

# Only fixed categories; never write arbitrary log messages, names, text, paths or exception strings.
EVENTS=(('Macro:','macro_completed'),('Macro cancelled:','macro_cancelled'),('Macro skipped:','macro_skipped'),('Macro error:','macro_error'),('Macro worker stopped:','worker_error'),('Interception stopped:','capture_error'),('Emergency stop:','emergency_stop'),('Filter cleanup warning:','filter_cleanup_warning'),('Filter reset requested','filter_reset'),('Fast start:','fast_start'),('PASSTHROUGH PASS','verification_pass'),('PASSTHROUGH TEST','verification_start'),('Engine stopped.','engine_stopped'),('Device-specific engine stopped.','capture_stopped'),('Starting ','engine_start'),('Receiver ','receiver_event'),('Watchdog:','watchdog'),('Recovery:','recovery'),('Profile saved:','profile_saved'),('Application settings saved.','settings_saved'),('Running and queued macros cancelled.','cancel_requested'),('Input release warning:','release_warning'))

class DiagnosticLog:
    def __init__(self, directory):
        self.directory=Path(directory); self.handler=None; self.error=False
        self.logger=logging.Logger('FLOW diagnostics'); self.logger.propagate=False
        try:
            self.directory.mkdir(parents=True,exist_ok=True)
            self.handler=RotatingFileHandler(self.directory/'events.log',maxBytes=256*1024,backupCount=3,encoding='utf-8')
            self.handler.setFormatter(logging.Formatter('%(message)s')); self.logger.addHandler(self.handler)
        except OSError: self.error=True
    def event(self, message):
        category=next((c for p,c in EVENTS if message.startswith(p)),None)
        if category and self.handler: self.logger.info(json.dumps({'utc':utc(),'event':category}))
    def close(self):
        if self.handler: self.logger.removeHandler(self.handler); self.handler.close(); self.handler=None
    def export(self, path, snapshot):
        path=Path(path)
        if path.resolve()==self.directory.resolve() or self.directory.resolve() in path.resolve().parents: raise ValueError('Choose an export location outside the diagnostic log folder.')
        entries=[]
        for p in reversed([self.directory/'events.log',*(self.directory/f'events.log.{i}' for i in range(1,4))]):
            if p.is_file():
                for line in p.read_text(encoding='utf-8',errors='replace').splitlines():
                    try:
                        e=json.loads(line)
                        if e.get('event') in {c for _,c in EVENTS} and isinstance(e.get('utc'),str): entries.append({'utc':e['utc'],'event':e['event']})
                    except (ValueError,AttributeError): pass
        from app_settings import atomic_json
        atomic_json(path,{'version':VERSION,'exported_utc':utc(),'metrics':snapshot,'events':entries[-5000:]})

class CrashMarker:
    def __init__(self,path):
        self.path=Path(path); self.previous_unclean=self.path.exists(); self.error=False
        try:
            from app_settings import atomic_json
            atomic_json(self.path,{'started_utc':utc(),'version':VERSION})
        except OSError: self.error=True
    def clean(self):
        if not self.error:
            try: self.path.unlink(missing_ok=True)
            except OSError: self.error=True


def latest_valid_backup(store, triggers, parser):
    from app_settings import read_profiles
    for p in sorted((Path(store).parent/'backups').glob('profiles_*.json'),reverse=True):
        try: return p,read_profiles(p,triggers,parser)
        except (OSError,ValueError,TypeError): continue
    return None,None
