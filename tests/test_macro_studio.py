import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from core.macro_library import Library, validate_script
from core.macro_recording import ShortcutRecorder

# Lightweight test parser mirrors the three-command contract. The actual GUI
# passes the unchanged v0.5.2 parse_macro function, not this stub.
def parser(script):
    lines=script.splitlines()
    if len(lines)>100: raise ValueError('Too many steps')
    for line in lines:
        kind,_,arg=line.partition(' ')
        if kind not in ('key','wait','text') or not arg: raise ValueError('Invalid action')
        if kind=='wait' and not 0<=int(arg)<=10000: raise ValueError('Invalid delay')

class LibraryTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/'library.json'; self.lib=Library(self.path,parser)
    def test_save_reload_unicode(self):
        self.lib.save('Test','key ctrl+c\nwait 150\ntext café')
        self.assertEqual(Library(self.path,parser).items,self.lib.items)
    def test_duplicate_rejected(self):
        self.lib.save('Test','key f11')
        with self.assertRaises(ValueError): self.lib.save('Test','key f10')
        self.assertEqual(self.lib.items['Test'],'key f11')
    def test_explicit_overwrite(self):
        self.lib.save('Test','key f11'); self.lib.save('Test','key f10',True)
        self.assertEqual(Library(self.path,parser).items['Test'],'key f10')
    def test_delete(self):
        self.lib.save('Test','key f11'); self.lib.delete('Test')
        self.assertEqual(Library(self.path,parser).items,{})
    def test_invalid_name(self):
        with self.assertRaises(ValueError): self.lib.save('  ','key f11')
        self.assertFalse(self.path.exists())
    def test_invalid_macro(self):
        with self.assertRaises(ValueError): self.lib.save('Test','click left')
        self.assertFalse(self.path.exists())
    def test_invalid_delay(self):
        with self.assertRaises(ValueError): validate_script('wait 10001',parser)
    def test_empty(self):
        with self.assertRaises(ValueError): validate_script('  \n',parser)
    def test_normalize(self):
        self.assertEqual(validate_script('  key a\n\n wait 2 ',parser),'key a\nwait 2')
    def test_invalid_library_preserved(self):
        self.path.write_text('broken')
        with self.assertRaises(ValueError): Library(self.path,parser)
        self.assertEqual(self.path.read_text(),'broken')
    def test_atomic_failure(self):
        self.lib.save('Test','key f11'); old=self.path.read_bytes()
        with patch('core.macro_library.os.replace',side_effect=OSError('denied')):
            with self.assertRaises(OSError): self.lib.save('Test','key f10',True)
        self.assertEqual(self.path.read_bytes(),old); self.assertEqual(self.lib.items['Test'],'key f11')
        self.assertEqual(list(self.path.parent.iterdir()),[self.path])
    def test_assignment_is_copy(self):
        self.lib.save('Test','key f11'); mapping={'F11 mode':self.lib.items['Test']}
        self.lib.save('Test','key f10',True); self.lib.delete('Test')
        self.assertEqual(mapping['F11 mode'],'key f11')

class RecorderTests(unittest.TestCase):
    def setUp(self): self.r=ShortcutRecorder()
    def tap(self,vk,t): self.r.event(vk,True,t); self.r.event(vk,False,t+.01)
    def test_chord(self):
        self.r.event(0xA2,True,1); self.r.event(0xA0,True,1.1); self.tap(0x53,1.2)
        self.assertEqual(self.r.lines,['key ctrl+shift+s'])
    def test_delay(self):
        self.tap(0x41,1); self.tap(0x42,1.15)
        self.assertEqual(self.r.lines,['key a','wait 150','key b'])
    def test_repeat(self):
        self.r.event(0x41,True,1); self.r.event(0x41,True,2)
        self.assertEqual(self.r.lines,['key a'])
    def test_release_modifier(self):
        self.r.event(0xA2,True,1); self.tap(0x43,1.1); self.r.event(0xA2,False,1.2); self.tap(0x41,1.3)
        self.assertEqual(self.r.lines[-1],'key a')
    def test_two_modifiers_same_type(self):
        self.r.event(0xA2,True,1); self.r.event(0xA3,True,1.1); self.r.event(0xA2,False,1.2); self.tap(0x43,1.3)
        self.assertEqual(self.r.lines,['key ctrl+c'])
    def test_injected_ignored(self):
        self.r.event(0x41,True,1,True); self.assertEqual(self.r.lines,[])
    def test_f12_stops(self):
        self.tap(0x7B,1); self.tap(0x41,2); self.assertTrue(self.r.stopped); self.assertEqual(self.r.lines,[])
    def test_long_delay_split(self):
        self.tap(0x41,1); self.tap(0x42,23)
        self.assertEqual(self.r.lines,['key a','wait 10000','wait 10000','wait 2000','key b'])
    def test_limit_atomic(self):
        self.r=ShortcutRecorder(2); self.tap(0x41,1); self.tap(0x42,2)
        self.assertEqual(self.r.lines,['key a']); self.assertTrue(self.r.stopped)
    def test_unknown_key_skipped(self):
        self.tap(0xBA,1); self.assertEqual(self.r.skipped,1); self.assertEqual(self.r.lines,[])
    def test_stop_no_more_events(self):
        self.r.stop('Time limit reached'); self.tap(0x41,1); self.assertEqual(self.r.lines,[])
    def test_preserve_stop_reason(self):
        self.r.stop('F12 pressed'); self.r.stop('Time limit reached'); self.assertEqual(self.r.reason,'F12 pressed')
    def test_no_leading_delay(self):
        self.tap(0x41,100); self.assertEqual(self.r.lines,['key a'])
    def test_win_shortcut(self):
        self.r.event(0x5B,True,1); self.tap(0x44,1.1); self.assertEqual(self.r.lines,['key win+d'])

if __name__=='__main__': unittest.main()
