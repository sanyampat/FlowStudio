import queue, threading, time
from pynput import keyboard, mouse

TRIGGERS = ['Side X1','Side X2','Middle click','Wheel up','Wheel down','Thumb left','Thumb right','F11 mode','Win+D mode']
ALIASES = {'win':'cmd','ctrl':'ctrl','shift':'shift','alt':'alt','esc':'esc','enter':'enter','space':'space','tab':'tab','volume_up':'media_volume_up','volume_down':'media_volume_down','mute':'media_volume_mute','play_pause':'media_play_pause'}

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
        elif command == 'key' and arg:
            keys=[]
            for token in arg.lower().split('+'):
                token=token.strip(); name=ALIASES.get(token,token)
                if len(token)==1: keys.append(token)
                elif hasattr(keyboard.Key,name): keys.append(getattr(keyboard.Key,name))
                else: raise ValueError('Unknown key: '+token)
            steps.append(('key',keys))
        else: raise ValueError('Use key, text, or wait: '+line)
    if len(steps)>100: raise ValueError('Maximum 100 steps')
    return steps

class Engine:
    def __init__(self, log):
        self.log=log; self.jobs=queue.Queue(32); self.mapping={}; self.enabled=False
        self.cancel=threading.Event(); self.held=set(); self.blocked=set(); self.mouse_blocked=set()
        self.k=None; self.m=None
        threading.Thread(target=self.worker,daemon=True).start()
    def configure(self,mapping): self.mapping={k:parse_macro(v) for k,v in mapping.items() if v.strip()}
    def enqueue(self,name):
        if not self.enabled or name not in self.mapping: return False
        try: self.jobs.put_nowait((name,self.mapping[name])); return True
        except queue.Full: return False
    def start(self):
        if self.enabled: return
        self.held.clear(); self.blocked.clear(); self.mouse_blocked.clear(); self.cancel.clear()
        self.k=keyboard.Listener(win32_event_filter=self.key_filter)
        self.m=mouse.Listener(win32_event_filter=self.mouse_filter)
        self.k.start(); self.m.start(); self.enabled=True
    def stop(self):
        self.enabled=False; self.cancel.set()
        for listener in (self.k,self.m):
            if listener: listener.stop()
        while True:
            try: self.jobs.get_nowait()
            except queue.Empty: break
    def key_filter(self,msg,d):
        if d.flags & 0x10: return True
        vk=d.vkCode; down=msg in (0x100,0x104); up=msg in (0x101,0x105)
        if up:
            self.held.discard(vk)
            if vk in self.blocked:
                self.blocked.discard(vk); self.k.suppress_event()
            return True
        if not down: return True
        if vk in self.blocked: self.k.suppress_event()
        repeat=vk in self.held; self.held.add(vk)
        # Escape hatch: Ctrl+Alt+F12, never remapped.
        if vk==0x7B and any(x in self.held for x in (0x11,0xA2,0xA3)) and any(x in self.held for x in (0x12,0xA4,0xA5)):
            self.enabled=False; self.cancel.set(); self.log('Emergency pause; click Stop before restarting.'); return True
        name='F11 mode' if vk==0x7A else 'Win+D mode' if vk==0x44 and self.held.intersection({0x5B,0x5C}) else None
        if name and not repeat and self.enqueue(name):
            self.blocked.add(vk); self.k.suppress_event()
        return True
    def mouse_filter(self,msg,d):
        if d.flags & 1: return True
        high=(d.mouseData>>16)&0xffff; signed=high if high<32768 else high-65536
        name=None; release=False
        if msg in (0x20B,0x20C): name={1:'Side X1',2:'Side X2'}.get(high); release=msg==0x20C
        elif msg in (0x207,0x208): name='Middle click'; release=msg==0x208
        elif msg==0x20A: name='Wheel up' if signed>0 else 'Wheel down'
        elif msg==0x20E: name='Thumb right' if signed>0 else 'Thumb left'
        if release:
            if name in self.mouse_blocked: self.mouse_blocked.discard(name); self.m.suppress_event()
        elif name and self.enqueue(name):
            if msg in (0x20B,0x207): self.mouse_blocked.add(name)
            self.m.suppress_event()
        return True
    def worker(self):
        controller=keyboard.Controller()
        while True:
            name,steps=self.jobs.get()
            try:
                # Wait for physical modifiers to be released (especially Win+D).
                deadline=time.monotonic()+2
                while self.held.intersection({0x5B,0x5C,0x11,0x12,0x10,0xA0,0xA1,0xA2,0xA3,0xA4,0xA5}) and time.monotonic()<deadline and not self.cancel.wait(.02): pass
                if self.cancel.is_set() or not self.enabled: continue
                if self.held.intersection({0x5B,0x5C,0x11,0x12,0x10,0xA0,0xA1,0xA2,0xA3,0xA4,0xA5}): continue
                for kind,value in steps:
                    if self.cancel.is_set() or not self.enabled: break
                    if kind=='wait': self.cancel.wait(value/1000)
                    elif kind=='text': controller.type(value)
                    else:
                        pressed=[]
                        try:
                            for key in value: controller.press(key); pressed.append(key)
                        finally:
                            for key in reversed(pressed): controller.release(key)
                self.log('Macro: '+name)
            except Exception as exc: self.log('Macro error: '+str(exc))
