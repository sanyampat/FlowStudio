import json, tempfile, threading, unittest
from pathlib import Path
from unittest.mock import patch
from core.app_profiles import Focus, Rules, ProfilePolicy, exe_key, play_guarded
from core.input_policy import Router, Key, Mouse

PROFILES={'Default':{'F11 mode':'text default','Side X1':'text copy'},'Code':{'F11 mode':'text code','Side X1':''},'Opera':{'Thumb right':'key ctrl+tab'}}
LINKS={'code.exe':'Code','opera.exe':'Opera'}
CODE=Focus(1,11,r'C:\Program Files\Microsoft VS Code\Code.exe')
OPERA=Focus(2,12,r'C:\Opera\opera.exe')
OTHER=Focus(3,13,r'C:\Windows\notepad.exe')

def parser(s): return [('text',s)]

class RuleTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup); self.path=Path(self.tmp.name)/'app_profiles.json'
    def test_default(self): self.assertEqual(Rules(self.path,PROFILES).fallback,'Default')
    def test_missing_default(self): self.assertIsNone(Rules(self.path,{'Code':{}}).fallback)
    def test_case_and_path(self): self.assertEqual(exe_key(r'C:\Program Files\Code.EXE'),'code.exe')
    def test_invalid(self):
        for name in ('','*.exe','code','test?.exe','.exe'):
            with self.subTest(name=name),self.assertRaises(ValueError): exe_key(name)
    def test_roundtrip(self):
        r=Rules(self.path,PROFILES); r.save(None,{'CODE.EXE':'Code'},PROFILES); new=Rules(self.path,PROFILES); self.assertIsNone(new.fallback); self.assertEqual(new.links,{'code.exe':'Code'})
    def test_duplicate(self):
        with self.assertRaises(ValueError): Rules.validate(None,{'code.exe':'Code','Code.EXE':'Default'},PROFILES)
    def test_missing_profile(self):
        with self.assertRaises(ValueError): Rules.validate(None,{'Code.exe':'Missing'},PROFILES)
    def test_missing_fallback(self):
        with self.assertRaises(ValueError): Rules.validate('Missing',{},PROFILES)
    def test_corrupt_preserved(self):
        self.path.write_text('broken')
        with self.assertRaises(ValueError): Rules(self.path,PROFILES)
        self.assertEqual(self.path.read_text(),'broken')
    def test_atomic_error(self):
        r=Rules(self.path,PROFILES); r.save('Default',LINKS,PROFILES); old=self.path.read_bytes()
        with patch('core.app_profiles.os.replace',side_effect=OSError('denied')):
            with self.assertRaises(OSError): r.save(None,{},PROFILES)
        self.assertEqual(self.path.read_bytes(),old); self.assertEqual(r.links,LINKS)

class PolicyTests(unittest.TestCase):
    def setUp(self): self.p=ProfilePolicy(PROFILES,'Default',LINKS,99,parser)
    def test_rules(self):
        self.assertEqual(self.p.choose(CODE),'Code'); self.assertEqual(self.p.choose(OPERA),'Opera')
    def test_fallback(self): self.assertEqual(self.p.choose(OTHER),'Default')
    def test_own_window(self): self.assertIsNone(self.p.choose(Focus(1,99,'python.exe')))
    def test_unknown(self): self.assertIsNone(self.p.choose(None)); self.assertIsNone(self.p.choose(Focus(1,22,'')))
    def test_no_fallback(self): self.assertIsNone(ProfilePolicy(PROFILES,None,LINKS,99,parser).choose(OTHER))
    def test_unmapped_no_inheritance(self): self.assertIsNone(self.p.resolve(CODE,'Side X1'))
    def test_union(self): self.assertEqual(set(self.p.union),{'F11 mode','Side X1','Thumb right'})
    def test_snapshot(self):
        p={'Default':{'F11 mode':'text old'}}; policy=ProfilePolicy(p,'Default',{},99,parser); p['Default']['F11 mode']='text new'; self.assertEqual(policy.resolve(OTHER,'F11 mode')[1],parser('text old'))
    def test_router_switch(self):
        current=[CODE]; jobs=[]
        def enqueue(name):
            result=self.p.resolve(current[0],name)
            if not result: return False
            jobs.append(result); return True
        r=Router(self.p.union,enqueue)
        self.assertEqual(r.key(Key(0x57,0),1),[]); self.assertEqual(r.key(Key(0x57,1),1.1),[])
        current[0]=OTHER
        self.assertEqual(r.key(Key(0x57,0),2),[]); self.assertEqual(r.key(Key(0x57,1),2.1),[])
        self.assertEqual([j[0] for j in jobs],['Code','Default'])
        current[0]=OPERA
        self.assertEqual(r.key(Key(0x57,0),3),[Key(0x57,0)]); self.assertEqual(r.key(Key(0x57,1),3.1),[Key(0x57,1)])
        self.assertIsNone(r.mouse(Mouse(0x800,rolling=120)))
    def test_release_after_focus_change(self):
        current=[CODE]; r=Router(self.p.union,lambda n:bool(self.p.resolve(current[0],n)))
        self.assertEqual(r.key(Key(0x57,0),1),[]); current[0]=OPERA; self.assertEqual(r.key(Key(0x57,1),2),[])

class FakeController:
    def __init__(self): self.events=[]
    def type(self,c): self.events.append(('type',c))
    def press(self,k): self.events.append(('press',k))
    def release(self,k): self.events.append(('release',k))

class PlaybackTests(unittest.TestCase):
    def test_play(self):
        c=FakeController(); self.assertTrue(play_guarded([('text','ab'),('key',['ctrl','c'])],lambda:True,c,threading.Event())); self.assertEqual(c.events,[('type','a'),('type','b'),('press','ctrl'),('press','c'),('release','c'),('release','ctrl')])
    def test_wrong_focus(self):
        c=FakeController(); self.assertFalse(play_guarded([('text','ab')],lambda:False,c,threading.Event())); self.assertEqual(c.events,[])
    def test_focus_change_mid_text(self):
        c=FakeController(); self.assertFalse(play_guarded([('text','abc')],lambda:len(c.events)<1,c,threading.Event())); self.assertEqual(c.events,[('type','a')])
    def test_release_on_focus_change(self):
        c=FakeController(); self.assertFalse(play_guarded([('key',['ctrl','c'])],lambda:not c.events,c,threading.Event())); self.assertEqual(c.events,[('press','ctrl'),('release','ctrl')])
    def test_cancel(self):
        cancel=threading.Event(); cancel.set(); c=FakeController(); self.assertFalse(play_guarded([('text','a')],lambda:True,c,cancel)); self.assertFalse(c.events)
    def test_delay_focus_loss(self):
        c=FakeController(); checks=iter([True,False]); self.assertFalse(play_guarded([('wait',100),('text','a')],lambda:next(checks),c,threading.Event())); self.assertFalse(c.events)

if __name__=='__main__': unittest.main()
