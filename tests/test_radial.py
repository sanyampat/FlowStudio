import json
import queue
import sys
import tempfile
import threading
import types
import unittest
from pathlib import Path
from unittest.mock import patch
from core.radial import SECTORS, Mailbox, RadialStore, sector, validate, check_conflicts
from core.input_policy import Mouse, Router
from core.app_profiles import Focus
from core.gestures import DEFAULTS

D=Mouse(0x100); U=Mouse(0x200)

def config(button='Side X2',slots=None):
    return {'button':button,'hold_ms':450,'distance':150,'slots':slots if slots is not None else {'N':{'label':'North','script':'text north'},'E':{'label':'East','script':'text east'}}}

def parser(s):
    if not s.startswith('text '): raise ValueError('bad script')
    return [('text',s[5:])]

class MathStoreTests(unittest.TestCase):
    def test_all_directions(self):
        points=[(0,-200),(200,-200),(200,0),(200,200),(0,200),(-200,200),(-200,0),(-200,-200)]
        self.assertEqual([sector(x,y,150) for x,y in points],list(SECTORS))
    def test_center_deadzone(self):
        self.assertIsNone(sector(0,0,150)); self.assertIsNone(sector(100,100,150)); self.assertEqual(sector(150,0,150),'E')
    def test_no_empty_rule(self): self.assertEqual(validate({'D':config(slots={})},parser),{})
    def test_invalid_fields(self):
        for bad in [dict(config(),button='F11 mode'),dict(config(),hold_ms=0),dict(config(),distance=True),dict(config(),slots={'Z':{'label':'Z','script':'text z'}}),dict(config(),slots={'N':{'label':'','script':'text a'}}),dict(config(),slots={'N':{'label':'A','script':'bad'}})]:
            with self.subTest(bad=bad),self.assertRaises(ValueError): validate({'D':bad},parser)
    def test_conflict_single_and_chord(self):
        for key in ('Side X2 | Long press','Side X1 + Side X2 | Combination'):
            with self.assertRaises(ValueError): check_conflicts({'D':config()},{'D':{key:'text x'}})
        check_conflicts({'D':config()},{'D':{'Side X1 | Long press':'text x'}})
    def test_store_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'radial.json'; s=RadialStore(p,parser); s.save({'D':config()}); self.assertEqual(RadialStore(p,parser).profiles,{'D':config()})
            old=p.read_bytes()
            with patch('core.radial.os.replace',side_effect=OSError('failed')):
                with self.assertRaises(OSError): s.save({})
            self.assertEqual(p.read_bytes(),old); self.assertEqual(s.profiles,{'D':config()})
    def test_corrupt_store(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'radial.json'; p.write_text('not json')
            with self.assertRaises(ValueError): RadialStore(p,parser)
            self.assertEqual(p.read_text(),'not json')
    def test_mailbox_serial_and_ack(self):
        b=Mailbox(); a=b.open('D',config()['slots']); b.presented(a); self.assertTrue(b.read().presented)
        c=b.open('D',config()['slots']); b.close(a); b.presented(a); b.select(a,'N'); self.assertEqual(b.read().serial,c); self.assertFalse(b.read().presented); self.assertIsNone(b.read().selected)

class FocusSource:
    def __init__(self): self.f=Focus(1,50000,'code.exe')
    def snapshot(self): return self.f
    def identity(self): return self.f.identity if self.f else None

class EngineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Existing tests isolate imports with patch.dict(sys.modules). Reuse their
        # already loaded module objects, avoiding a second core.engine instance.
        import core
        modules={f'core.{name}':getattr(core,name) for name in ('engine','advanced_engine','gesture_engine','smart_engine') if hasattr(core,name)}
        modules['pynput']=types.SimpleNamespace(keyboard=types.SimpleNamespace())
        with patch.dict(sys.modules,modules):
            from core.radial_engine import RadialEngine
        cls.engine_type=RadialEngine
    def setUp(self): self.f=FocusSource(); self.e=self.engine_type(lambda _:None,self.f)
    def make(self,mapping=None,auto=False,rule=None,gestures=None):
        if auto: self.e.configure_auto({'Code':{},'Other':{}},None,{'code.exe':'Code','other.exe':'Other'}); name='Code'
        else: self.e.configure(mapping or {}); name='Default'
        if gestures: self.e.configure_gestures(name,DEFAULTS,{name:gestures})
        self.e.configure_radial(name,{name:rule or config()}); self.e.enabled=self.e.ready=True; self.r=self.e.make_router(); return self.r
    def event(self,m,t): return self.e.route_mouse(self.r,m,t)
    def open(self,ack=True):
        self.event(D,0); self.e.tick_mouse(self.r,.46); view=self.e.radial_mailbox.read(); self.assertIsNotNone(view)
        if ack: self.e.radial_mailbox.presented(view.serial)
    def job(self): return self.e.jobs.get_nowait()[1]
    def test_disabled_baseline(self):
        self.e.configure({'Side X2':'text tap'}); self.assertIs(type(self.e.make_router()),Router); self.assertEqual(self.e.extra_mouse_mask(),0)
    def test_short_tap_macro(self):
        self.make({'Side X2':'text tap'}); self.assertEqual(self.event(D,0),[]); self.assertEqual(self.event(U,.2),[]); self.assertEqual(self.job(),('Side X2',[('text','tap')]))
    def test_short_tap_native(self):
        self.make(); self.assertEqual(self.event(D,0),[]); self.assertEqual(self.event(U,.2),[D,U]); self.assertTrue(self.e.jobs.empty())
    def test_hold_opens_and_routes_movement(self):
        self.make(); self.assertEqual(self.e.extra_mouse_mask(),0x1000); self.open(); m=Mouse(0,x=200); self.assertEqual(self.event(m,.6),[m]); self.assertEqual(self.e.radial_mailbox.read().selected,'E'); self.assertEqual(self.event(U,.7),[]); self.assertIsNone(self.e.radial_mailbox.read()); self.assertEqual(self.job()[2],[('text','east')]); self.assertTrue(self.e.jobs.empty())
    def test_center_cancel(self):
        self.make({'Side X2':'text tap'}); self.open(); self.event(Mouse(0,x=200),.6); self.event(Mouse(0,x=-200),.7); self.event(U,.8); self.assertTrue(self.e.jobs.empty())
    def test_unassigned_cancel(self):
        self.make(); self.open(); self.event(Mouse(0,y=200),.6); self.event(U,.8); self.assertTrue(self.e.jobs.empty())
    def test_unshown_menu_never_fires(self):
        self.make(); self.open(False); self.event(Mouse(0,x=200),.6); self.event(U,.8); self.assertTrue(self.e.jobs.empty())
    def test_focus_change_cancel(self):
        self.make(); self.open(); self.event(Mouse(0,x=200),.6); old=self.f.f; self.f.f=Focus(2,50001,'other.exe'); self.e.tick_mouse(self.r,.7); self.f.f=old; self.event(U,.8); self.assertIsNone(self.e.radial_mailbox.read()); self.assertTrue(self.e.jobs.empty())
    def test_cancel_macros_clears_overlay(self):
        self.make(); self.open(); self.event(Mouse(0,x=200),.6); self.e.cancel_macros(); self.event(U,.8); self.assertIsNone(self.e.radial_mailbox.read()); self.assertTrue(self.e.jobs.empty())
    def test_cancel_before_hold(self):
        self.make(); self.event(D,0); self.e.cancel_macros(); self.e.tick_mouse(self.r,.5); self.event(U,.8); self.assertIsNone(self.e.radial_mailbox.read()); self.assertTrue(self.e.jobs.empty())
    def test_timeout(self):
        self.make(); self.open(); self.event(Mouse(0,x=200),.6); self.e.tick_mouse(self.r,16); self.event(U,17); self.assertIsNone(self.e.radial_mailbox.read()); self.assertTrue(self.e.jobs.empty())
    def test_movement_before_hold_ignored(self):
        self.make(); self.event(D,0); self.event(Mouse(0,x=200),.2); self.e.tick_mouse(self.r,.5); v=self.e.radial_mailbox.read(); self.e.radial_mailbox.presented(v.serial); self.event(U,.6); self.assertTrue(self.e.jobs.empty())
    def test_other_button_cancels_and_passes(self):
        self.make(); self.open(); self.event(Mouse(0,x=200),.6); other=Mouse(0x40); self.assertEqual(self.event(other,.7),[other]); self.event(U,.8); self.assertTrue(self.e.jobs.empty())
    def test_auto_profile_and_unlinked_passthrough(self):
        self.make(auto=True); self.open(); self.event(Mouse(0,y=-200),.6); self.event(U,.7); self.assertEqual(self.job()[1:],('Code',[('text','north')],(1,50000)))
        self.f.f=Focus(2,50001,'other.exe'); self.assertEqual(self.event(D,2),[D]); self.assertEqual(self.event(U,2.6),[U]); self.assertIsNone(self.e.radial_mailbox.read())
    def test_other_gesture_preserved(self):
        self.make(gestures={'Side X1 | Long press':'text hold'}); self.event(Mouse(0x40),0); self.event(Mouse(0x80),1); self.assertEqual(self.job()[1],[('text','hold')])
    def test_conflicting_gesture_blocks_config(self):
        with self.assertRaises(ValueError): self.make(gestures={'Side X2 | Long press':'text hold'})
    def test_full_queue_no_native_fallback(self):
        self.make(); self.open(); self.event(Mouse(0,x=200),.6)
        for _ in range(32): self.e.jobs.put_nowait('busy')
        self.assertEqual(self.event(U,.7),[]); self.assertEqual(self.e.jobs.qsize(),32)
    def test_stale_epoch_rejected(self):
        self.make(); token=self.e.jobs.epoch; self.e.cancel_macros(); self.assertFalse(self.e.fire_radial(('Default',(1,50000)),'N',token)); self.assertTrue(self.e.jobs.empty())
    def test_stop_closes_mailbox(self):
        self.make(); self.open(); self.e.stop(); self.assertIsNone(self.e.radial_mailbox.read())

if __name__=='__main__': unittest.main()
