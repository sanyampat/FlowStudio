import ctypes
import os
import queue
import sys
import threading
import time
import types
import unittest
from unittest.mock import patch, Mock

from core.advanced_macro import play, parse_extra, launch_local
from core.advanced_recording import ActionRecorder
from core.gestures import DEFAULTS, validate
from core.app_profiles import Focus
from core.input_policy import Mouse
with patch.dict(sys.modules, {'pynput':types.SimpleNamespace(keyboard=types.SimpleNamespace())}):
    from core.engine import parse_macro
    from core.advanced_engine import AdvancedEngine, JobQueue, CombinedCancel, HoldJob

KEYBOARD=types.SimpleNamespace(Key=types.SimpleNamespace(ctrl='CTRL',shift='SHIFT',cmd='WIN',enter='ENTER',f11='F11'))

class FakeKeyboard:
    def __init__(self): self.events=[]; self.pressed=set(); self.on_press=lambda _:None
    def press(self,k): self.events.append(('down',k)); self.pressed.add(k); self.on_press(k)
    def release(self,k): self.events.append(('up',k)); self.pressed.discard(k)
    def type(self,v): self.events.append(('text',v))

class FakeMouse(FakeKeyboard):
    def button(self,b): return b
    def scroll(self,x,y): self.events.append(('scroll',x,y))
    @property
    def position(self): return None
    @position.setter
    def position(self,v): self.events.append(('move',*v))

class ParserTests(unittest.TestCase):
    def parse(self,text):
        with patch.dict(parse_macro.__globals__,{'keyboard':KEYBOARD}): return parse_macro(text)
    def test_legacy(self): self.assertEqual(self.parse('key ctrl+c\nwait 150\ntext Hello'),[('key',['CTRL','c']),('wait',150),('text','Hello')])
    def test_all_actions(self):
        s='repeat 3\nkeydown ctrl\nkeyup ctrl\nmove -10 45\nclick left\nmousedown x2\nmouseup x2\nscroll 1 -2\nlaunch https://example.com\nscript C:\\My Scripts\\hi.py'
        self.assertEqual(self.parse(s),[('repeat',3),('keydown','CTRL'),('keyup','CTRL'),('move',(-10,45)),('click','left'),('mousedown','x2'),('mouseup','x2'),('scroll',(1,-2)),('launch','https://example.com'),('script',r'C:\My Scripts\hi.py')])
    def test_bad_repeat(self):
        for s in ('repeat 0\ntext hi','repeat 21\ntext hi','repeat 2','text a\nrepeat 2','repeat 2\nrepeat 3\ntext a'):
            with self.subTest(s=s),self.assertRaises(ValueError): self.parse(s)
    def test_bad_inputs(self):
        for s in ('keydown ctrl+a','click unknown','scroll 101 0','move 50000 1','move a 1','launch relative.exe','launch file:///test','launch https://','launch https://a:b@example.com','script C:\\a.exe','script C:\\a.py --arg','script \\\\server\\a.py','launch C:relative.exe'):
            with self.subTest(s=s),self.assertRaises(ValueError): self.parse(s)
    def test_file_with_spaces(self): self.assertEqual(self.parse(r'launch C:\My Folder\test.exe'),[('launch',r'C:\My Folder\test.exe')])
    def test_empty_legacy(self): self.assertEqual(self.parse(' '),[])
    def test_action_limit(self):
        with self.assertRaises(ValueError): self.parse('text x\n'*101)
    def test_hold_conflicts(self):
        with self.assertRaisesRegex(ValueError,'only gesture'): validate(DEFAULTS,{'D':{'Side X1 | Hold to repeat':'text a','Side X1 | Long press':'text b'}},self.parse)
    def test_hold_chord_conflict(self):
        with self.assertRaisesRegex(ValueError,'only gesture'): validate(DEFAULTS,{'D':{'Side X1 | Hold to repeat':'text a','Side X1 + Side X2 | Combination':'text b'}},self.parse)
    def test_hold_launch_rejected(self):
        with self.assertRaisesRegex(ValueError,'cannot launch'): validate(DEFAULTS,{'D':{'Side X1 | Hold to repeat':'launch https://example.com'}},self.parse)

class PlaybackTests(unittest.TestCase):
    def setUp(self): self.k=FakeKeyboard(); self.m=FakeMouse(); self.cancel=threading.Event(); self.launch=Mock()
    def play(self,steps,valid=lambda:True,allow=False): return play(steps,valid,self.k,lambda:self.m,self.cancel,allow,self.launch)
    def test_key_hold_and_shortcut(self):
        self.assertTrue(self.play([('keydown','ctrl'),('key',['ctrl','a']),('keyup','ctrl')]))
        self.assertEqual(self.k.events,[('down','ctrl'),('down','a'),('up','a'),('up','ctrl')]); self.assertFalse(self.k.pressed)
    def test_repeat(self):
        self.assertTrue(self.play([('repeat',3),('text','x'),('keydown','a')]))
        self.assertEqual(self.k.events,[('text','x'),('down','a'),('up','a')]*3)
    def test_mouse(self):
        self.assertTrue(self.play([('move',(-10,20)),('click','left'),('scroll',(2,-1)),('mousedown','right'),('move',(0,0)),('mouseup','right')]))
        self.assertEqual(self.m.events,[('move',-10,20),('down','left'),('up','left'),('scroll',2,-1),('down','right'),('move',0,0),('up','right')])
    def test_cancel_releases_both(self):
        def valid(): return len(self.m.events)<1
        self.assertFalse(self.play([('keydown','shift'),('mousedown','left'),('text','never')],valid))
        self.assertFalse(self.k.pressed); self.assertFalse(self.m.pressed)
        self.assertEqual(self.k.events,[('down','shift'),('up','shift')])
    def test_cancel_in_wait(self):
        self.k.on_press=lambda _:self.cancel.set()
        self.assertFalse(self.play([('keydown','a'),('wait',10000),('text','never')]))
        self.assertEqual(self.k.events,[('down','a'),('up','a')])
    def test_cleanup_on_exception(self):
        self.launch.side_effect=OSError('fail')
        with self.assertRaises(OSError): self.play([('keydown','ctrl'),('mousedown','left'),('launch','https://example.com')],allow=True)
        self.assertFalse(self.k.pressed); self.assertFalse(self.m.pressed)
    def test_launch_requires_permission_before_other_actions(self):
        with self.assertRaises(RuntimeError): self.play([('text','x'),('launch','https://example.com')])
        self.assertFalse(self.k.events); self.launch.assert_not_called()
    def test_launch_opt_in(self):
        self.assertTrue(self.play([('launch','https://example.com'),('script',r'C:\a.py')],allow=True)); self.assertEqual(self.launch.call_count,2)
    def test_unowned_release_no_effect(self):
        self.assertTrue(self.play([('keyup','ctrl'),('mouseup','left')])); self.assertFalse(self.k.events); self.assertFalse(self.m.events)
    def test_cancel_text_characterwise(self):
        self.assertFalse(self.play([('text','abc')],lambda:not self.k.events)); self.assertEqual(self.k.events,[('text','a')])
    def test_legacy_no_mouse_initialization(self):
        def fail(): raise AssertionError('Mouse controller must not be created')
        self.assertTrue(play([('key',['a'])],lambda:True,self.k,fail,self.cancel))
    def test_launch_script_argv(self):
        with patch('core.advanced_macro.os.path.isfile',return_value=True), patch('core.advanced_macro.subprocess.Popen') as popen:
            launch_local('script',r'C:\A B\test.py')
            self.assertEqual(popen.call_args.args[0],[sys.executable,r'C:\A B\test.py']); self.assertFalse(popen.call_args.kwargs['shell'])
    def test_powershell_no_policy_bypass(self):
        with patch('core.advanced_macro.os.path.isfile',return_value=True), patch('core.advanced_macro.subprocess.Popen') as popen:
            launch_local('script',r'C:\A B\test.ps1')
            self.assertEqual(popen.call_args.args[0][1:],['-NoProfile','-NonInteractive','-File',r'C:\A B\test.ps1']); self.assertFalse(popen.call_args.kwargs['shell'])

class RecordingTests(unittest.TestCase):
    def test_mixed_order_and_timing(self):
        r=ActionRecorder(); r.event(0x41,True,0); r.mouse_event(0x201,10,20,0,0,.1); r.mouse_event(0x202,10,20,0,0,.2); r.event(0x41,False,.3); r.stop()
        self.assertEqual(r.lines,['keydown a','wait 100','move 10 20','mousedown left','wait 100','mouseup left','wait 100','keyup a'])
    def test_cleanup_at_limit(self):
        r=ActionRecorder(2); r.event(0x41,True,0); self.assertTrue(r.stopped); self.assertEqual(r.lines,['keydown a','keyup a'])
    def test_stop_releases_reverse(self):
        r=ActionRecorder(); r.event(0xA2,True,0); r.mouse_event(0x204,2,3,0,0,.1); r.event(0x7B,True,.2)
        self.assertEqual(r.lines[-2:],['mouseup right','keyup ctrl']); self.assertNotIn('keydown f12',r.lines)
    def test_ignore_injected_and_repeats(self):
        r=ActionRecorder(); r.event(0x41,True,0,True); r.mouse_event(0x201,1,2,0,1,0); r.event(0x41,True,.1); r.event(0x41,True,.2); r.event(0x41,False,.3); self.assertEqual(r.lines,['keydown a','wait 200','keyup a'])
    def test_unmatched_release_ignored(self):
        r=ActionRecorder(); r.event(0x41,False,0); r.mouse_event(0x202,1,1,0,0,0); self.assertFalse(r.lines)
    def test_scroll_signed_and_fraction(self):
        r=ActionRecorder(); r.mouse_event(0x20A,2,3,60<<16,0,0); self.assertFalse(r.lines); r.mouse_event(0x20A,2,3,60<<16,0,.1); r.mouse_event(0x20E,2,3,((-120)&0xffff)<<16,0,.2)
        self.assertEqual(r.lines,['move 2 3','scroll 0 1','wait 100','scroll -1 0'])
    def test_side_buttons(self):
        r=ActionRecorder(); r.mouse_event(0x20B,1,1,2<<16,0,0); r.mouse_event(0x20C,1,1,2<<16,0,.1); self.assertEqual(r.lines,['move 1 1','mousedown x2','wait 100','mouseup x2'])
    def test_modifier_aliases(self):
        r=ActionRecorder(); r.event(0xA2,True,0); r.event(0xA3,True,.1); r.event(0xA2,False,.2); r.event(0xA3,False,.3); self.assertEqual(r.lines,['keydown ctrl','wait 300','keyup ctrl'])
    def test_drag_endpoints(self):
        r=ActionRecorder(); r.mouse_event(0x201,1,1,0,0,0); r.mouse_event(0x200,5,5,0,0,.1); r.mouse_event(0x202,7,7,0,0,.2); self.assertEqual(r.lines,['move 1 1','mousedown left','wait 200','move 7 7','mouseup left'])

class Foreground:
    def __init__(self): self.focus=Focus(1,50000,'notepad.exe')
    def snapshot(self): return self.focus
    def identity(self): return self.focus.identity if self.focus else None

class EngineTests(unittest.TestCase):
    def setUp(self): self.f=Foreground(); self.e=AdvancedEngine(lambda _:None,self.f); self.e.configure({'Side X1':'text tap'}); self.e.configure_gestures('Default',DEFAULTS,{'Default':{'Side X1 | Hold to repeat':'text hold'}}); self.e.enabled=self.e.ready=True; self.r=self.e.make_router()
    def test_tap_stays_tap(self):
        self.r.mouse_events(Mouse(0x40),0); self.r.mouse_events(Mouse(0x80),.1); _,job=self.e.jobs.get_nowait(); self.assertEqual(job,('Side X1',[('text','tap')]))
    def test_hold_one_job_release(self):
        self.r.mouse_events(Mouse(0x40),0); self.r.mouse_tick(.49); self.assertTrue(self.e.jobs.empty()); self.r.mouse_tick(.51); self.r.mouse_tick(.8); _,job=self.e.jobs.get_nowait(); self.assertIsInstance(job,HoldJob); self.assertFalse(job.released.is_set()); self.assertTrue(self.e.jobs.empty()); self.r.mouse_events(Mouse(0x80),1); self.assertTrue(job.released.is_set()); self.assertTrue(self.e.jobs.empty())
    def test_focus_change_cancels_hold(self):
        self.r.mouse_events(Mouse(0x40),0); self.r.mouse_tick(.51); _,job=self.e.jobs.get_nowait(); self.f.focus=Focus(2,50001,'code.exe'); self.r.mouse_tick(.7); self.assertTrue(job.released.is_set())
    def test_queue_cancel_inflight_and_pending(self):
        q=JobQueue(); q.put_nowait('a'); q.put_nowait('b'); t,j=q.get_nowait(); q.cancel_all(); self.assertTrue(t.is_set()); self.assertTrue(q.empty()); q.put_nowait('c'); t2,j2=q.get_nowait(); self.assertFalse(t2.is_set()); self.assertEqual(j2,'c'); q.task_done(); q.task_done(); self.assertEqual(q.unfinished_tasks,0)
    def test_auto_hold_uses_selected_profile(self):
        self.e.configure_auto({'Default':{},'Editor':{}},None,{'notepad.exe':'Editor'}); self.e.configure_gestures('Default',DEFAULTS,{'Editor':{'Side X1 | Hold to repeat':'text auto'}}); r=self.e.make_router(); r.mouse_events(Mouse(0x40),0); r.mouse_tick(.6); _,job=self.e.jobs.get_nowait(); self.assertEqual(job.steps,[('text','auto')])
    def test_queue_full_falls_back(self):
        for _ in range(32): self.e.jobs.put_nowait('busy')
        self.r.mouse_events(Mouse(0x40),0); self.r.mouse_tick(.6); self.assertEqual(self.r.mouse_events(Mouse(0x80),.7),[Mouse(0x40),Mouse(0x80)])
    def test_worker_cancels_hold_during_playback(self):
        k=FakeKeyboard(); released=threading.Event(); k.on_press=lambda _:released.set()
        job=HoldJob('test',[('keydown','a'),('wait',10000)],self.f.identity(),released,time.monotonic()+30); self.e.jobs.put_nowait(job)
        fake=types.SimpleNamespace(keyboard=types.SimpleNamespace(Controller=lambda:k))
        with patch.dict(sys.modules,{'pynput':fake}),patch.object(ctypes,'windll',types.SimpleNamespace(user32=types.SimpleNamespace(GetAsyncKeyState=lambda _:0)),create=True):
            t=threading.Thread(target=self.e.worker); t.start(); self.assertTrue(released.wait(1)); self.e.cancel.set(); t.join(1)
        self.assertFalse(t.is_alive()); self.assertEqual(k.events,[('down','a'),('up','a')]); self.assertFalse(k.pressed)
    def test_combined_cancel(self):
        a,b=threading.Event(),threading.Event(); c=CombinedCancel(a,b); b.set(); self.assertTrue(c.wait(1))

if __name__=='__main__': unittest.main()
