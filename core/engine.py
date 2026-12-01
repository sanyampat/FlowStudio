import queue, threading, time
from pynput import keyboard
import ctypes
from .interception import Driver, verify_receiver
from .filter_session import FilterSession, Calibration, KEY_FILTER
from .input_policy import Router
from .advanced_macro import parse_extra

TRIGGERS = ['Side X1','Side X2','Middle click','Wheel up','Wheel down','Thumb left','Thumb right','F11 mode','Win+D mode']
ALIASES = {'win':'cmd','ctrl':'ctrl','shift':'shift','alt':'alt','esc':'esc','enter':'enter','space':'space','tab':'tab','volume_up':'media_volume_up','volume_down':'media_volume_down','mute':'media_volume_mute','play_pause':'media_play_pause'}

def parse_keys(arg):
    keys=[]
    for token in arg.lower().split('+'):
        token=token.strip(); name=ALIASES.get(token,token)
        if len(token)==1: keys.append(token)
        elif hasattr(keyboard.Key,name): keys.append(getattr(keyboard.Key,name))
        else: raise ValueError('Unknown key: '+token)
    return keys


def parse_macro(text):
    steps=[]
    for line in text.splitlines():
        line=line.strip()
        if not line: continue
        command, _, arg=line.partition(' ')
        if command == 'wait':
            n=int(arg)
            if not 0<=n<=10000: raise ValueError('Wait must be 0–10000 ms')
            steps.append(('wait',n))
        elif command == 'text' and arg: steps.append(('text',arg))
        elif command == 'key' and arg: steps.append(('key',parse_keys(arg)))
        else:
            if command=='repeat' and steps: raise ValueError('repeat must be the first action.')
            steps.append(parse_extra(command,arg,parse_keys))
    if len(steps)>100: raise ValueError('Maximum 100 steps')
    if len(steps)==1 and steps[0][0]=='repeat': raise ValueError('Add actions after repeat.')
    return steps

class Engine:
    def __init__(self, log):
        self.log=log; self.mapping={}; self.enabled=False; self.ready=False
        self.cancel=threading.Event(); self.thread=None; self.player=None
        self.jobs=self.make_jobs()
        self.verify_startup=True

    def make_jobs(self): return queue.Queue(32)

    @property
    def running(self):
        return bool(self.thread and self.thread.is_alive()) or bool(self.player and self.player.is_alive())

    def configure(self,mapping):
        if self.running: raise RuntimeError('Stop the engine before changing mappings.')
        self.mapping={k:parse_macro(v) for k,v in mapping.items() if v.strip()}

    def start(self):
        if self.running: raise RuntimeError('Previous engine is still stopping. Wait or close the application.')
        if not self.mapping: raise RuntimeError('Assign at least one macro before starting.')
        verify_receiver()
        driver=Driver()
        try:
            keyslot,mouseslot,identities=driver.targets()
            session=FilterSession(driver,identities)
            session.prepare()
        except Exception:
            driver.close(); raise
        self.cancel=threading.Event(); self.jobs=self.make_jobs(); self.enabled=True; self.ready=False
        self.player=threading.Thread(target=self.worker,daemon=True,name='FLOW macros')
        self.thread=threading.Thread(target=self.capture,args=(driver,session,keyslot,mouseslot,identities),daemon=True,name='FLOW receiver')
        self.player.start(); self.thread.start()

    def enqueue(self,name):
        if not self.enabled or not self.ready or self.cancel.is_set() or name not in self.mapping: return False
        try: self.jobs.put_nowait((name,self.mapping[name])); return True
        except queue.Full: return False

    def stop(self):
        self.enabled=False; self.ready=False; self.cancel.set()
        for thread in (self.thread,self.player):
            if thread and thread is not threading.current_thread() and thread.is_alive(): thread.join(timeout=1)

    def make_router(self):
        return Router(self.mapping,self.enqueue)

    def extra_mouse_mask(self): return 0

    def route_mouse(self,router,event,now):
        out=router.mouse(event)
        return [] if out is None else [out]

    def tick_mouse(self,router,now): return []

    def capture(self,driver,session,keyslot,mouseslot,identities):
        diag=getattr(self,"metrics",None)
        reason="capture_error"
        filters=[]
        try:
            router=self.make_router()
            # Filter only matched slots; no global keyboard or mouse hooks.
            if {'F11 mode','Win+D mode'} & self.mapping.keys():
                filters.append(keyslot)
                verified=session.apply(keyslot,KEY_FILTER)
                self.log(f'Keyboard slot {keyslot}: SET succeeded; readback {"verified" if verified else "unavailable"}.')
            mask=self.extra_mouse_mask()
            for names,bits in [(('Middle click',),0x30),(('Side X1',),0xC0),(('Side X2',),0x300),(('Wheel up','Wheel down'),0x400),(('Thumb left','Thumb right'),0x800)]:
                if set(names)&self.mapping.keys(): mask|=bits
            if mask:
                filters.append(mouseslot)
                verified=session.apply(mouseslot,mask)
                self.log(f'Mouse slot {mouseslot}: SET succeeded; readback {"verified" if verified else "unavailable"}.')
            if not filters:
                raise RuntimeError('No supported mapped controls found.')
            calibration=Calibration(filters)
            deadline=time.monotonic()+30
            if self.verify_startup:
                self.log('PASSTHROUGH TEST (30s): press and release a mapped control on each listed interface. First events remain normal.')
                if keyslot in filters: self.log('Test keyboard interface: press and release the mouse extra button (F11 or Win+D mode).')
                if mouseslot in filters: self.log('Test mouse interface: press/release a mapped mouse button or turn a mapped wheel.')
            else:
                # SET success and target identity checks are mandatory in either mode.
                # Missing readback is not proof of activation. User opted into fast start.
                verify_receiver()
                if any(driver.identity(s)!=i for s,i in identities.items()):
                    raise RuntimeError('Receiver identity changed before activation.')
                if self.cancel.is_set(): return
                self.ready=True
                if diag: diag.ready()
                self.log('Fast start: filters requested successfully; manual passthrough skipped. Device-specific macros active.')
            next_check=0
            state=ctypes.windll.user32.GetAsyncKeyState
            while not self.cancel.is_set():
                if diag: diag.beat("capture")
                if all(state(v)&0x8000 for v in (0x11,0x12,0x7B)):
                    if diag: diag.stop('emergency')
                    self.log('Emergency stop: Ctrl+Alt+F12.'); break
                now=time.monotonic()
                if not self.ready and now>=deadline:
                    raise RuntimeError('Passthrough test timed out; no macros activated. Retry and test each requested interface.')
                if now>=next_check:
                    try: verify_receiver()
                    except Exception:
                        reason="receiver_check_failed"
                        raise
                    if any(driver.identity(s)!=i for s,i in identities.items()): raise RuntimeError('Receiver identity changed; reconnect and restart.')
                    next_check=now+1
                slot=driver.wait(25)
                if slot:
                    event=driver.receive(slot)
                    if event is None:
                        reason='receiver_check_failed'
                        raise RuntimeError('Driver receive failed or device disconnected.')
                    # Fail open on an unexpected slot or identity change.
                    if slot not in filters or driver.identity(slot)!=identities.get(slot):
                        driver.send(slot,event); raise RuntimeError('Unexpected source; input forwarded and engine stopped.')
                    if self.cancel.is_set(): driver.send(slot,event); break
                    if not self.ready:
                        # Never suppress or run a macro during the live test.
                        driver.send(slot,event)
                        before=set(calibration.seen)
                        passed=calibration.observe(slot,event)
                        for confirmed in sorted(calibration.seen-before):
                            self.log(f'Live input received and forwarded: slot {confirmed}.')
                        if passed:
                            self.ready=True
                            if diag: diag.ready()
                            self.log('PASSTHROUGH PASS — device-specific macro engine active. Press again to test a macro.')
                        continue
                    event_start=time.perf_counter() if diag else 0
                    if slot==keyslot:
                        for out in router.key(event,time.monotonic()): driver.send(slot,out)
                    elif slot==mouseslot:
                        for out in self.route_mouse(router,event,time.monotonic()): driver.send(slot,out)
                    if diag: diag.sample("input_ms",time.perf_counter()-event_start); diag.inc("input_reports")
                if self.ready and mouseslot in filters:
                    for out in self.tick_mouse(router,time.monotonic()): driver.send(mouseslot,out)
                if self.ready and keyslot in filters:
                    for out in router.expire(time.monotonic()): driver.send(keyslot,out)
        except Exception as exc:
            self.log('Interception stopped: '+str(exc))
        finally:
            if diag: diag.stop(reason)
            self.enabled=False; self.ready=False; self.cancel.set()
            # Always attempt to remove every filter, even after an error.
            for slot in filters:
                try:
                    verified=session.clear(slot)
                    self.log(f'Filter reset requested successfully on slot {slot}; readback {"verified" if verified else "unavailable"}.')
                except Exception as exc: self.log('Filter cleanup warning: '+str(exc))
            # Drain any remaining queued events unchanged (bounded).
            try:
                for _ in range(128):
                    slot=driver.wait(0)
                    if not slot: break
                    event=driver.receive(slot)
                    if event is None: break
                    driver.send(slot,event)
            except Exception as exc: self.log('Drain warning: '+str(exc))
            finally: driver.close()
            self.log('Device-specific engine stopped.')

    def worker(self):
        try:
            controller=keyboard.Controller()
            state=ctypes.windll.user32.GetAsyncKeyState
            while not self.cancel.is_set():
                try: name,steps=self.jobs.get(timeout=.1)
                except queue.Empty: continue
                try:
                    # Don't inject a shortcut while the real keyboard has a modifier held.
                    deadline=time.monotonic()+2
                    mods=(0x10,0x11,0x12,0x5B,0x5C)
                    while any(state(v)&0x8000 for v in mods) and time.monotonic()<deadline and not self.cancel.wait(.02): pass
                    if self.cancel.is_set(): break
                    if any(state(v)&0x8000 for v in mods):
                        self.log('Macro skipped: keyboard modifier held.'); continue
                    for kind,value in steps:
                        if self.cancel.is_set(): break
                        if kind=='wait': self.cancel.wait(value/1000)
                        elif kind=='text': controller.type(value)
                        else:
                            pressed=[]
                            try:
                                for key in value: controller.press(key); pressed.append(key)
                            finally:
                                for key in reversed(pressed): controller.release(key)
                    if not self.cancel.is_set(): self.log('Macro: '+name)
                except Exception as exc: self.log('Macro error: '+str(exc))
        except Exception as exc:
            self.log('Macro worker stopped: '+str(exc)); self.cancel.set(); self.enabled=False
