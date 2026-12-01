import ctypes, sys, types, unittest
from unittest.mock import patch
from core.input_policy import Mouse
from core.filter_session import Calibration
with patch.dict(sys.modules, {'pynput':types.SimpleNamespace(keyboard=types.SimpleNamespace())}):
    from core.engine import Engine

class FastStartTests(unittest.TestCase):
    def run_engine(self,verify=False,fail=False):
        logs=[]; e=Engine(logs.append); e.configure({'Side X1':'text test'}); e.verify_startup=verify; e.enabled=True
        ids={3:'keyboard',14:'mouse'}
        class Driver:
            def __init__(self): self.events=[Mouse(0x40),Mouse(0x80)]; self.sent=[]; self.closed=False
            def identity(self,s): return ids[s]
            def wait(self,ms):
                if self.events: return 14
                e.cancel.set(); return 0
            def receive(self,s): return self.events.pop(0)
            def send(self,s,m): self.sent.append((s,m))
            def close(self): self.closed=True
        class Session:
            def __init__(self): self.cleared=[]
            def apply(self,s,m):
                if fail: raise RuntimeError('SET failed')
                return False
            def clear(self,s): self.cleared.append(s); return False
        d=Driver(); s=Session()
        with patch.dict(Engine.capture.__globals__, {'verify_receiver':lambda:None}),patch.object(ctypes,'windll',types.SimpleNamespace(user32=types.SimpleNamespace(GetAsyncKeyState=lambda _:0)),create=True):
            e.capture(d,s,3,14,ids)
        return e,d,s,logs
    def test_fast_start_first_press(self):
        e,d,s,logs=self.run_engine(); self.assertEqual(e.jobs.get_nowait()[0],'Side X1'); self.assertEqual(d.sent,[]); self.assertEqual(s.cleared,[14]); self.assertTrue(d.closed); self.assertTrue(any('Fast start:' in x for x in logs))
    def test_manual_verification_first_press_forwarded(self):
        e,d,s,logs=self.run_engine(True); self.assertTrue(e.jobs.empty()); self.assertEqual(d.sent,[(14,Mouse(0x40)),(14,Mouse(0x80))]); self.assertTrue(any('PASSTHROUGH PASS' in x for x in logs))
    def test_failed_set_never_activates(self):
        e,d,s,logs=self.run_engine(fail=True); self.assertTrue(e.jobs.empty()); self.assertTrue(d.closed); self.assertEqual(s.cleared,[14]); self.assertFalse(any('Fast start:' in x for x in logs))
