"""Pure device-event routing. No Windows APIs or driver needed for tests."""
from dataclasses import dataclass, replace

@dataclass(frozen=True)
class Key:
    code: int
    state: int
    information: int = 0

@dataclass(frozen=True)
class Mouse:
    state: int
    flags: int = 0
    rolling: int = 0
    x: int = 0
    y: int = 0
    information: int = 0

BUTTONS = ((0x10,0x20,'Middle click'), (0x40,0x80,'Side X1'), (0x100,0x200,'Side X2'))

class Router:
    def __init__(self, mapped, enqueue):
        self.mapped = frozenset(mapped)
        self.enqueue = enqueue
        self.blocked_keys = set()
        self.passed_keys = set()
        self.blocked_mouse = set()
        self.passed_mouse = set()
        self.pending_win = None
        self.pending_since = 0
        self.chord_consumed = False

    def fire(self, name):
        return name in self.mapped and self.enqueue(name)

    def flush_win(self):
        if self.pending_win is None: return []
        k = self.pending_win
        self.pending_win = None
        self.passed_keys.add((k.code,k.state&6))
        return [k]

    def expire(self, now):
        if self.pending_win is not None and now-self.pending_since >= .25:
            return self.flush_win()
        return []

    def key(self,k,now):
        out=self.expire(now)
        # Preserve nonstandard terminal-services flags, E1 sequences, etc.
        if k.state & ~3:
            return out+self.flush_win()+[k]
        ident=(k.code,k.state&6); up=bool(k.state&1)
        win=(k.code in (0x5B,0x5C) and bool(k.state&2))
        if up:
            if ident in self.blocked_keys:
                self.blocked_keys.discard(ident)
                if win: self.chord_consumed=False
                return out
            if win and self.pending_win is not None and self.pending_win.code==k.code:
                out+=self.flush_win()
            elif self.pending_win is not None:
                out+=self.flush_win()
            self.passed_keys.discard(ident)
            return out+[k]
        if ident in self.blocked_keys: return out
        if win and 'Win+D mode' in self.mapped and ident not in self.passed_keys:
            if self.pending_win is None:
                self.pending_win=k; self.pending_since=now
            elif self.pending_win.code!=k.code:
                return out+self.flush_win()+[k]
            return out
        if k.code==0x20 and not k.state&2 and self.pending_win is not None:
            if self.fire('Win+D mode'):
                w=self.pending_win; self.pending_win=None
                self.blocked_keys.update({(w.code,w.state&6),ident})
                self.chord_consumed=True
                return out
        out+=self.flush_win()
        if k.code==0x57 and not k.state&2 and ident not in self.passed_keys and self.fire('F11 mode'):
            self.blocked_keys.add(ident); return out
        self.passed_keys.add(ident)
        return out+[k]

    def mouse(self,m):
        state=m.state; rolling=m.rolling
        for down,up,name in BUTTONS:
            if state&down:
                if name in self.blocked_mouse or (name not in self.passed_mouse and self.fire(name)):
                    self.blocked_mouse.add(name); state&=~down
                else: self.passed_mouse.add(name)
            if state&up:
                if name in self.blocked_mouse:
                    self.blocked_mouse.discard(name); state&=~up
                self.passed_mouse.discard(name)
        # Simultaneous wheel flags share one rolling field; preserve ambiguous packets.
        if rolling and (state&0xC00) in (0x400,0x800):
            bit=state&0xC00
            name=('Wheel up' if rolling>0 else 'Wheel down') if bit==0x400 else ('Thumb right' if rolling>0 else 'Thumb left')
            if self.fire(name): state&=~bit; rolling=0
        if not state and not m.x and not m.y and not m.flags: return None
        return replace(m,state=state,rolling=rolling)
