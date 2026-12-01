"""Engine integration with simulated focus, driver and playback dependencies."""
import ctypes, queue, sys, types, unittest
from unittest.mock import patch
from core.app_profiles import Focus
from core.input_policy import Mouse, Key, Router
from core.gestures import DEFAULTS, GestureRouter
# No OS input hooks or keyboard controller are instantiated in these tests.
with patch.dict(sys.modules, {'pynput':types.SimpleNamespace(keyboard=types.SimpleNamespace())}):
    from core.gesture_engine import GestureEngine

class Foreground:
    def __init__(self): self.focus=Focus(1,50000,'code.exe')
    def snapshot(self): return self.focus
    def identity(self): return self.focus.identity if self.focus else None

class Tests(unittest.TestCase):
    def setUp(self): self.f=Foreground(); self.logs=[]; self.e=GestureEngine(self.logs.append,self.f)
    def ready(self): self.e.enabled=self.e.ready=True
    def test_disabled_original(self):
        self.e.configure({'Side X1':'text single'}); self.assertIs(type(self.e.make_router()),Router); self.assertEqual(self.e.extra_mouse_mask(),0)
    def test_gesture_only_manual(self):
        self.e.configure({}); self.e.configure_gestures('Default',DEFAULTS,{'Default':{'Side X1 | Long press':'text hold'}}); self.ready(); self.assertEqual(self.e.mapping,{'Side X1':[]}); self.assertFalse(self.e.enqueue('Side X1'))
        r=self.e.make_router(); self.assertIsInstance(r,GestureRouter); self.e.route_mouse(r,Mouse(0x40),0); self.assertEqual(self.e.route_mouse(r,Mouse(0x80),1),[])
        self.assertEqual(self.e.jobs.get_nowait(),('Side X1 | Long press',[('text','hold')],(1,50000)))
    def test_auto_rules_union_and_scope(self):
        self.e.configure_auto({'Default':{},'Code':{},'Opera':{}},None,{'code.exe':'Code','opera.exe':'Opera'}); self.e.configure_gestures('Default',DEFAULTS,{'Default':{'Middle click | Move left':'text ignored'},'Code':{'Side X1 | Long press':'text code'},'Opera':{'Side X2 | Long press':'text opera'}}); self.ready()
        self.assertEqual(set(self.e.mapping),{'Side X1','Side X2'}); self.assertEqual(self.e.extra_mouse_mask(),0); r=self.e.make_router(); self.assertEqual(r.mouse_events(Mouse(0x100),0),[Mouse(0x100)]); self.assertEqual(r.mouse_events(Mouse(0x200),.1),[Mouse(0x200)])
        r.mouse_events(Mouse(0x40),1); r.mouse_events(Mouse(0x80),2); self.assertEqual(self.e.jobs.get_nowait(),('Side X1 | Long press','Code',[('text','code')],(1,50000)))
        self.f.focus=Focus(2,50001,'opera.exe'); r.mouse_events(Mouse(0x100),3); r.mouse_events(Mouse(0x200),4); self.assertEqual(self.e.jobs.get_nowait(),('Side X2 | Long press','Opera',[('text','opera')],(2,50001)))
    def test_movement_mask_only_when_needed(self):
        self.e.configure({}); self.e.configure_gestures('Default',DEFAULTS,{'Default':{'Side X1 | Move right':'text move'}}); self.assertEqual(self.e.extra_mouse_mask(),0x1000)
        self.e.configure({'Side X1':'text normal'}); self.assertEqual(self.e.extra_mouse_mask(),0); self.assertFalse(self.e.gesture_rules)
    def test_no_focus_original(self):
        self.e.configure({}); self.e.configure_gestures('Default',DEFAULTS,{'Default':{'Side X1 | Long press':'text hold'}}); self.ready(); self.f.focus=None; r=self.e.make_router(); self.assertEqual(r.mouse_events(Mouse(0x40),0),[Mouse(0x40)]); self.assertEqual(r.mouse_events(Mouse(0x80),1),[Mouse(0x80)])
    def test_full_queue_fallback(self):
        self.e.configure({}); self.e.configure_gestures('Default',DEFAULTS,{'Default':{'Side X1 | Long press':'text hold'}}); self.ready(); self.e.jobs=queue.Queue(1); self.e.jobs.put_nowait('busy'); r=self.e.make_router(); r.mouse_events(Mouse(0x40),0); self.assertEqual(r.mouse_events(Mouse(0x80),1),[Mouse(0x40),Mouse(0x80)])
    def test_capture_calibration_and_mask(self):
        # Real capture loop with fake transport: only the exact mouse slot is filtered,
        # calibration forwards the first press, then gesture route handles motion.
        self.e.configure({}); self.e.configure_gestures('Default',DEFAULTS,{'Default':{'Side X1 | Move right':'text move'}}); self.e.enabled=True
        e=self.e; ids={3:'keyboard',14:'mouse'}
        class Driver:
            def __init__(self): self.events=[Mouse(0x40),Mouse(0x80),Mouse(0x40),Mouse(0,x=250),Mouse(0x80)]; self.sent=[]; self.closed=False
            def identity(self,s): return ids[s]
            def wait(self,ms):
                if self.events: return 14
                e.cancel.set(); return 0
            def receive(self,s): return self.events.pop(0)
            def send(self,s,m): self.sent.append((s,m))
            def close(self): self.closed=True
        class Session:
            def __init__(self): self.applied=[]; self.cleared=[]
            def apply(self,s,m): self.applied.append((s,m)); return False
            def clear(self,s): self.cleared.append(s); return False
        d=Driver(); s=Session()
        with patch('core.engine.verify_receiver'),patch.object(ctypes,'windll',types.SimpleNamespace(user32=types.SimpleNamespace(GetAsyncKeyState=lambda _:0)),create=True):
            e.capture(d,s,3,14,ids)
        self.assertEqual(s.applied,[(14,0x10c0)]); self.assertEqual(s.cleared,[14]); self.assertTrue(d.closed); self.assertEqual(d.sent,[(14,Mouse(0x40)),(14,Mouse(0x80)),(14,Mouse(0,x=250))]); self.assertEqual(e.jobs.get_nowait()[0],'Side X1 | Move right')
if __name__=='__main__': unittest.main()
