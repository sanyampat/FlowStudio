"""Explicit session recording of supported key/button transitions and scroll.
No input suppression, no filesystem writes, no continuous pointer tracking.
"""
from .macro_recording import MODS, KEYS, STOP_KEY
from .macro_library import MAX_WAIT, MAX_STEPS

MOUSE_MESSAGES = {0x201:('left',True),0x202:('left',False),0x204:('right',True),0x205:('right',False),0x207:('middle',True),0x208:('middle',False)}

class ActionRecorder:
    def __init__(self,limit=MAX_STEPS):
        self.limit=limit; self.lines=[]; self.held=[]; self.vks={}; self.last=None; self.position=None; self.stopped=False; self.skipped=0; self.reason=''; self.wheels={0x20A:0,0x20E:0}
    def stop(self,reason='Stopped'):
        if self.stopped: return
        self.stopped=True; self.reason=reason
        for kind,key in reversed(self.held): self.lines.append(f'{kind}up {key}')
        self.held.clear(); self.vks.clear()
    def commit(self,steps,now,held):
        if self.stopped: return False
        delay=[]
        if self.last is not None:
            ms=max(0,round((now-self.last)*1000))
            while ms:
                n=min(ms,MAX_WAIT); delay.append(f'wait {n}'); ms-=n
                if len(delay)>self.limit: self.stop('Action limit reached'); return False
        # Reserve enough lines to release every recorded held input.
        if len(self.lines)+len(delay)+len(steps)+len(held)>self.limit:
            self.stop('Action limit reached'); return False
        self.lines.extend(delay+steps); self.held=held; self.last=now
        if len(self.lines)+len(held)>=self.limit: self.stop('Action limit reached')
        return True
    def event(self,vk,down,now,injected=False):
        if self.stopped or injected: return
        if vk==STOP_KEY:
            if down: self.stop('F12 pressed')
            return
        if down:
            if vk in self.vks: return
            name=MODS.get(vk) or KEYS.get(vk)
            if not name: self.skipped+=1; return
            self.vks[vk]=name
            item=('key',name)
            if item not in self.held: self.commit(['keydown '+name],now,self.held+[item])
        else:
            name=self.vks.pop(vk,None); item=('key',name)
            if name and name not in self.vks.values() and item in self.held:
                self.commit(['keyup '+name],now,[i for i in self.held if i!=item])
    def mouse_event(self,msg,x,y,data,flags,now):
        if self.stopped or flags&3: return
        pos=(x,y)
        if any(abs(v)>32767 for v in pos): self.skipped+=1; return
        move=[] if self.position==pos else [f'move {x} {y}']
        if msg in (0x20A,0x20E):
            raw=(data>>16)&0xffff; delta=raw-65536 if raw&0x8000 else raw
            total=self.wheels[msg]+delta; ticks=int(total/120); self.wheels[msg]=total-ticks*120
            if not ticks: return
            if abs(ticks)>100: self.skipped+=1; return
            dx,dy=(ticks,0) if msg==0x20E else (0,ticks)
            if self.commit(move+[f'scroll {dx} {dy}'],now,self.held[:]): self.position=pos
            return
        button=MOUSE_MESSAGES.get(msg)
        if msg in (0x20B,0x20C):
            number=(data>>16)&0xffff
            if number in (1,2): button=(f'x{number}',msg==0x20B)
        if not button: return
        name,down=button; item=('mouse',name)
        if down and item not in self.held:
            if self.commit(move+['mousedown '+name],now,self.held+[item]): self.position=pos
        elif not down and item in self.held:
            if self.commit(move+['mouseup '+name],now,[i for i in self.held if i!=item]): self.position=pos
