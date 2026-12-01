"""Radial routing layer; inherits the validated device capture loop unchanged."""
from dataclasses import dataclass
from .advanced_engine import AdvancedEngine
from .engine import parse_macro
from .gestures import GestureRouter, DEFAULTS, BITS
from .radial import Mailbox, MARKER, validate, check_conflicts, sector


@dataclass
class Menu:
    name: str
    held: object
    rule: dict
    token: object
    serial: int
    since: float
    x: int = 0
    y: int = 0
    selected: object = None


class RadialRouter(GestureRouter):
    def __init__(self,*args,radial,mailbox,epoch,fire_radial,**kwargs):
        super().__init__(*args,**kwargs)
        self.radial=radial; self.mailbox=mailbox; self.epoch=epoch; self.fire_radial=fire_radial
        self.tokens={}; self.menu=None
    def close_menu(self):
        if self.menu: self.mailbox.close(self.menu.serial); self.menu=None
    def menu_valid(self,m,now):
        view=self.mailbox.read()
        return (not m.token.is_set() and self.valid(m.held.context) and now-m.since<15 and view is not None and view.serial==m.serial)
    def mouse_tick(self,now):
        out=super().mouse_tick(now)
        if self.menu and not self.menu_valid(self.menu,now): self.close_menu()
        for name,h in self.held.items():
            if name+MARKER not in h.rules or h.consumed: continue
            token=self.tokens.get(name)
            if token is None: continue
            if token.is_set(): h.consumed=True; continue
            rule=self.radial[h.context[0]]
            if now-h.since>=rule['hold_ms']/1000:
                h.consumed=True  # opening/cancelling never falls back to a native click
                if self.menu is not None or not self.valid(h.context): continue
                serial=self.mailbox.open(h.context[0],rule['slots'])
                self.menu=Menu(name,h,rule,token,serial,now)
        return out
    def mouse_events(self,m,now):
        out=self.mouse_tick(now)
        active=self.menu
        if active:
            # Movement after opening, not movement while waiting for the hold threshold.
            if not m.flags & ~0x8:
                active.x+=m.x; active.y+=m.y
                choice=sector(active.x,active.y,active.rule['distance'])
                if choice!=active.selected:
                    active.selected=choice; self.mailbox.select(active.serial,choice)
            # A second intercepted button cancels the menu; its own input routes normally.
            if any(name!=active.name and m.state&down for name,(down,up) in BITS.items()):
                self.close_menu()
            elif m.state&BITS[active.name][1]:
                view=self.mailbox.read()
                if (self.menu_valid(active,now) and view and view.presented and active.selected in active.rule['slots']):
                    self.fire_radial(active.held.context,active.selected,active.token)
                self.close_menu()
        before=set(self.held)
        out+=super().mouse_events(m,now)
        for name in set(self.held)-before:
            if name+MARKER in self.held[name].rules: self.tokens[name]=self.epoch()
        for name in set(self.tokens)-set(self.held): self.tokens.pop(name,None)
        return out


class RadialEngine(AdvancedEngine):
    def __init__(self,log,foreground):
        super().__init__(log,foreground); self.radial_rules={}; self.radial_steps={}; self.radial_mailbox=Mailbox()
    def configure(self,mapping):
        super().configure(mapping); self.radial_rules={}; self.radial_steps={}; self.radial_mailbox.close()
    def configure_auto(self,profiles,fallback,links):
        super().configure_auto(profiles,fallback,links); self.radial_rules={}; self.radial_steps={}; self.radial_mailbox.close()
    def configure_radial(self,profile,rules):
        if self.running: raise RuntimeError('Stop engine before changing radial settings.')
        names=set(self.policy.profiles) if self.policy is not None else {profile}
        rules={n:r for n,r in validate(rules,parse_macro).items() if n in names}
        check_conflicts(rules,self.gesture_rules)
        self.manual_profile=profile; self.radial_rules=rules
        self.radial_steps={n:{s:parse_macro(v['script']) for s,v in r['slots'].items()} for n,r in rules.items()}
        self.mapping=dict(self.mapping)
        for r in rules.values(): self.mapping.setdefault(r['button'],[])
    def make_router(self):
        if not self.radial_rules: return super().make_router()
        rules={n:dict(r) for n,r in self.gesture_rules.items()}
        for n,r in self.radial_rules.items(): rules.setdefault(n,{})[r['button']+MARKER]=''
        router=RadialRouter(self.mapping,self.enqueue,self.gesture_settings or DEFAULTS,rules,self.context,self.valid_context,self.fire_gesture,radial=self.radial_rules,mailbox=self.radial_mailbox,epoch=lambda:self.jobs.epoch,fire_radial=self.fire_radial)
        router.start_repeat=self.start_repeat
        return router
    def extra_mouse_mask(self): return super().extra_mouse_mask() | (0x1000 if self.radial_rules else 0)
    def fire_radial(self,ctx,choice,token):
        if token.is_set() or not self.valid_context(ctx): return False
        profile,target=ctx; steps=self.radial_steps.get(profile,{}).get(choice)
        if not steps: return False
        jobs=self.jobs; name='Radial '+choice+' · '+self.radial_rules[profile]['slots'][choice]['label']
        # Check queue generation under the same lock used by cancel_all.
        with jobs.not_full:
            if token.is_set() or jobs.epoch is not token or self.cancel.is_set(): return False
            if jobs._qsize()>=jobs.maxsize:
                diag=getattr(self,'metrics',None)
                if diag: diag.inc('queue_full')
                return False
            jobs._put((name,profile,steps,target)); jobs.unfinished_tasks+=1; jobs.not_empty.notify()
        return True
    def cancel_macros(self):
        super().cancel_macros(); self.radial_mailbox.close()
    def stop(self):
        super().stop(); self.radial_mailbox.close()
    def capture(self,*args):
        try: return super().capture(*args)
        finally: self.radial_mailbox.close()
