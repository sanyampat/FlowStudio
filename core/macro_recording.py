"""Bounded, opt-in shortcut recorder. No input suppression or file writes.
Converts supported Windows VK events to the existing key/wait macro DSL.
Not a raw mouse recorder, text IME recorder or key-hold recorder.
"""
from .macro_library import MAX_STEPS, MAX_WAIT

MODS = {0x10:'shift',0xA0:'shift',0xA1:'shift',0x11:'ctrl',0xA2:'ctrl',0xA3:'ctrl',0x12:'alt',0xA4:'alt',0xA5:'alt',0x5B:'win',0x5C:'win'}
KEYS = {0x08:'backspace',0x09:'tab',0x0D:'enter',0x1B:'esc',0x20:'space',0x21:'page_up',0x22:'page_down',0x23:'end',0x24:'home',0x25:'left',0x26:'up',0x27:'right',0x28:'down',0x2D:'insert',0x2E:'delete',0xAD:'mute',0xAE:'volume_down',0xAF:'volume_up',0xB3:'play_pause'}
KEYS.update({v:chr(v).lower() for v in range(0x41,0x5B)})
KEYS.update({v:chr(v) for v in range(0x30,0x3A)})
KEYS.update({0x70+i:'f'+str(i+1) for i in range(11)})
STOP_KEY = 0x7B  # F12 is reserved while recording

class ShortcutRecorder:
    def __init__(self, limit=MAX_STEPS):
        self.limit=limit
        self.lines=[]
        self.held=set()
        self.last=None
        self.stopped=False
        self.skipped=0
        self.reason=''

    def stop(self, reason='Stopped'):
        if not self.stopped:
            self.stopped=True; self.reason=reason
        self.held.clear()

    def event(self, vk, down, now, injected=False):
        if self.stopped or injected: return
        if not down:
            self.held.discard(vk); return
        if vk==STOP_KEY:
            self.stop('F12 pressed'); return
        if vk in self.held: return  # ignore repeats
        self.held.add(vk)
        if vk in MODS: return
        key=KEYS.get(vk)
        if key is None:
            self.skipped+=1; return
        modifiers={MODS[v] for v in self.held if v in MODS}
        tokens=[m for m in ('ctrl','alt','shift','win') if m in modifiers]+[key]
        steps=[]
        if self.last is not None:
            remaining=max(0, round((now-self.last)*1000))
            while remaining>0:
                if len(self.lines)+len(steps)>=self.limit:
                    self.stop('Action limit reached'); return
                n=min(remaining,MAX_WAIT); steps.append(f'wait {n}'); remaining-=n
        steps.append('key '+'+'.join(tokens))
        if len(self.lines)+len(steps)>self.limit:
            self.stop('Action limit reached'); return
        self.lines.extend(steps); self.last=now
        if len(self.lines)>=self.limit: self.stop('Action limit reached')
