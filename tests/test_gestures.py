import tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from core.gestures import (GestureRouter, GestureStore, DEFAULTS, rule_key, involved, validate)
from core.input_policy import Mouse, Key

X1D,X1U=Mouse(0x40),Mouse(0x80)
X2D,X2U=Mouse(0x100),Mouse(0x200)
MD,MU=Mouse(0x10),Mouse(0x20)
def parser(s):
    if not s.startswith('text '): raise ValueError('invalid')
    return [('text',s[5:])]

def rules(*args): return {rule_key(c,m):'text '+m for c,m in args}

class RouterTests(unittest.TestCase):
    def make(self,entries,normal=(),accept=True):
        self.focus=('Default',(1,1)); self.jobs=[]; self.normal=[]; self.accept=accept
        def fire(ctx,key):
            if not self.accept: return False
            self.jobs.append((ctx,key)); return True
        def enqueue(name):
            if name not in normal: return False
            self.normal.append(name); return True
        self.r=GestureRouter(set(normal)|involved(entries),enqueue,DEFAULTS,{'Default':entries},lambda:self.focus,lambda c:c==self.focus,fire)
        return self.r
    def send(self,m,t): return self.r.mouse_events(m,t)
    def test_no_gesture_original(self):
        self.make({}); self.assertEqual(self.send(X1D,0),[X1D]); self.assertEqual(self.send(X1U,.1),[X1U])
    def test_hold_fires_on_release(self):
        self.make(rules(('Side X1','Long press'))); self.assertEqual(self.send(X1D,0),[]); self.assertEqual(self.r.mouse_tick(.8),[]); self.assertEqual(self.send(X1U,.8),[]); self.assertEqual(len(self.jobs),1)
    def test_short_native_fallback(self):
        self.make(rules(('Side X1','Long press'))); self.send(X1D,0); self.assertEqual(self.send(X1U,.1),[X1D,X1U]); self.assertFalse(self.jobs)
    def test_short_macro_fallback(self):
        self.make(rules(('Side X1','Long press')),('Side X1',)); self.send(X1D,0); self.assertEqual(self.send(X1U,.1),[]); self.assertEqual(self.normal,['Side X1'])
    def test_single_double_timeout(self):
        self.make(rules(('Side X1','Double press'))); self.send(X1D,0); self.assertEqual(self.send(X1U,.1),[]); self.assertEqual(self.r.mouse_tick(.2),[]); self.assertEqual(self.r.mouse_tick(.36),[X1D,X1U]); self.assertFalse(self.jobs)
    def test_double(self):
        self.make(rules(('Side X1','Double press'))); self.send(X1D,0); self.send(X1U,.05); self.send(X1D,.18); self.assertEqual(self.send(X1U,.22),[]); self.assertEqual(self.jobs[0][1],'Side X1 | Double press'); self.assertEqual(self.r.mouse_tick(1),[])
    def test_slow_double_two_singles(self):
        self.make(rules(('Side X1','Double press'))); self.send(X1D,0); self.send(X1U,.05); self.assertEqual(self.send(X1D,.5),[X1D,X1U]); self.send(X1U,.55); self.assertEqual(self.r.mouse_tick(.9),[X1D,X1U]); self.assertFalse(self.jobs)
    def test_second_long(self):
        self.make(rules(('Side X1','Double press'),('Side X1','Long press'))); self.send(X1D,0); self.send(X1U,.05); self.send(X1D,.15); self.assertEqual(self.send(X1U,.8),[X1D,X1U]); self.assertEqual(self.jobs[0][1],'Side X1 | Long press')
    def test_chord_both_orders(self):
        for a,b,c,d in [(X1D,X2D,X1U,X2U),(X2D,X1D,X2U,X1U)]:
            self.make(rules(('Side X1 + Side X2','Combination'))); self.send(a,0); self.assertEqual(self.send(b,.1),[]); self.assertEqual(self.send(c,.15),[]); self.assertEqual(self.send(d,.2),[]); self.assertEqual(len(self.jobs),1)
    def test_chord_late_fallback(self):
        self.make(rules(('Side X1 + Side X2','Combination'))); self.send(X1D,0); self.send(X2D,.3); self.assertEqual(self.send(X1U,.4),[X1D,X1U]); self.assertEqual(self.send(X2U,.5),[X2D,X2U]); self.assertFalse(self.jobs)
    def test_chord_same_packet(self):
        self.make(rules(('Side X1 + Side X2','Combination'))); self.assertEqual(self.send(Mouse(0x140),0),[]); self.assertEqual(self.send(Mouse(0x280),.1),[]); self.assertEqual(len(self.jobs),1)
    def test_middle_chord(self):
        self.make(rules(('Side X1 + Middle click','Combination'))); self.send(MD,0); self.send(X1D,.1); self.assertEqual(len(self.jobs),1); self.assertEqual(self.send(MU,.2),[]); self.assertEqual(self.send(X1U,.3),[])
    def test_directions(self):
        for mode,x,y in [('Move left',-200,10),('Move right',200,10),('Move up',10,-200),('Move down',10,200)]:
            self.make(rules(('Side X1',mode))); self.send(X1D,0); m=Mouse(0,x=x,y=y); self.assertEqual(self.send(m,.1),[m]); self.assertEqual(self.send(X1U,.2),[]); self.assertEqual(self.jobs[0][1],'Side X1 | '+mode)
    def test_direction_priority(self):
        self.make(rules(('Side X1','Move right'),('Side X1','Long press'))); self.send(X1D,0); self.send(Mouse(0,x=200),.2); self.send(X1U,1); self.assertEqual(self.jobs[0][1],'Side X1 | Move right')
    def test_diagonal_no_direction(self):
        self.make(rules(('Side X1','Move right'))); self.send(X1D,0); self.send(Mouse(0,x=250,y=250),.1); self.assertEqual(self.send(X1U,.2),[X1D,X1U]); self.assertFalse(self.jobs)
    def test_absolute_not_counted(self):
        self.make(rules(('Side X1','Move right'))); self.send(X1D,0); self.send(Mouse(0,flags=1,x=20000),.1); self.assertEqual(self.send(X1U,.2),[X1D,X1U])
    def test_other_bits_and_movement_unchanged(self):
        self.make(rules(('Side X1','Long press'))); m=Mouse(0x441,rolling=120,x=4,y=5,information=7); self.assertEqual(self.send(m,0),[Mouse(0x401,rolling=120,x=4,y=5,information=7)])
    def test_focus_change_during_hold(self):
        self.make(rules(('Side X1','Long press'))); self.send(X1D,0); self.focus=('Other',(2,2)); self.assertEqual(self.send(X1U,1),[]); self.assertFalse(self.jobs)
    def test_observed_focus_change_then_return(self):
        self.make(rules(('Side X1','Long press'))); self.send(X1D,0); old=self.focus; self.focus=('Other',(2,2)); self.r.mouse_tick(.2); self.focus=old; self.assertEqual(self.send(X1U,1),[]); self.assertFalse(self.jobs)
    def test_focus_change_pending(self):
        self.make(rules(('Side X1','Double press'))); self.send(X1D,0); self.send(X1U,.05); self.focus=('Other',(2,2)); self.assertEqual(self.r.mouse_tick(.4),[]); self.assertFalse(self.jobs)
    def test_unlinked_app_immediate(self):
        self.make(rules(('Side X1','Long press'))); self.focus=None; self.assertEqual(self.send(X1D,0),[X1D]); self.assertEqual(self.send(X1U,.1),[X1U])
    def test_unmanaged_press_then_focus_change(self):
        self.make(rules(('Side X1','Long press'))); self.focus=None; self.assertEqual(self.send(X1D,0),[X1D]); self.focus=('Default',(1,1)); self.assertEqual(self.send(X1U,1),[X1U]); self.assertFalse(self.jobs)
    def test_queue_failure_native_fallback(self):
        self.make(rules(('Side X1','Long press')),accept=False); self.send(X1D,0); self.assertEqual(self.send(X1U,1),[X1D,X1U]); self.assertFalse(self.jobs)
    def test_repeat_down_does_not_duplicate(self):
        self.make(rules(('Side X1','Long press'))); self.send(X1D,0); self.send(X1D,.2); self.send(X1U,.8); self.assertEqual(len(self.jobs),1)
    def test_keyboard_path_unchanged(self):
        self.make(rules(('Side X1','Long press')),('F11 mode',)); self.assertEqual(self.r.key(Key(0x57,0),0),[]); self.assertEqual(self.r.key(Key(0x57,1),.1),[]); self.assertEqual(self.normal,['F11 mode'])
    def test_other_mouse_buttons_unchanged(self):
        self.make(rules(('Side X1','Long press'))); self.assertEqual(self.send(MD,0),[MD]); self.assertEqual(self.send(MU,.1),[MU])

class StoreTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup); self.path=Path(tmp.name)/'gestures.json'
    def test_defaults(self): self.assertEqual(GestureStore(self.path,parser).settings,DEFAULTS)
    def test_roundtrip(self):
        s=GestureStore(self.path,parser); r={'Default':rules(('Side X1','Long press'))}; s.save(DEFAULTS,r); self.assertEqual(GestureStore(self.path,parser).rules,r)
    def test_invalid_timing(self):
        with self.assertRaises(ValueError): validate(dict(DEFAULTS,hold_ms=0),{},parser)
    def test_invalid_control(self):
        with self.assertRaises(ValueError): validate(DEFAULTS,{'Default':{'F11 mode | Long press':'text no'}},parser)
    def test_invalid_script(self):
        with self.assertRaises(ValueError): validate(DEFAULTS,{'Default':{'Side X1 | Long press':'invalid'}},parser)
    def test_atomic_failure(self):
        s=GestureStore(self.path,parser); s.save(DEFAULTS,{}); old=self.path.read_bytes()
        with patch('core.gestures.os.replace',side_effect=OSError('denied')):
            with self.assertRaises(OSError): s.save(DEFAULTS,{'Default':rules(('Side X1','Long press'))})
        self.assertEqual(self.path.read_bytes(),old); self.assertEqual(s.rules,{})
    def test_corrupt_preserved(self):
        self.path.write_text('broken');
        with self.assertRaises(ValueError): GestureStore(self.path,parser)
        self.assertEqual(self.path.read_text(),'broken')
if __name__=='__main__': unittest.main()
