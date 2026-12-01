import unittest
from core.input_policy import Key, Mouse, Router
from core.interception import TARGET, KeyStroke, MouseStroke
import ctypes

class PolicyTests(unittest.TestCase):
    def setUp(self): self.fired=[]
    def router(self,*names): return Router(names,lambda name: self.fired.append(name) or True)
    def test_f11_pair(self):
        r=self.router('F11 mode')
        for k in (Key(0x57,0),Key(0x57,0),Key(0x57,1)): self.assertEqual(r.key(k,0),[])
        self.assertEqual(self.fired,['F11 mode'])
    def test_win_d(self):
        r=self.router('Win+D mode')
        for k in (Key(0x5B,2),Key(0x20,0),Key(0x20,1),Key(0x5B,3)): self.assertEqual(r.key(k,0),[])
        self.assertEqual(self.fired,['Win+D mode'])
    def test_win_alone(self):
        r=self.router('Win+D mode'); a,b=Key(0x5B,2),Key(0x5B,3)
        self.assertEqual(r.key(a,0),[]); self.assertEqual(r.key(b,.1),[a,b])
    def test_unmapped_win_chord(self):
        r=self.router('Win+D mode'); a,b=Key(0x5B,2),Key(0x12,0)
        self.assertEqual(r.key(a,0),[]); self.assertEqual(r.key(b,.1),[a,b])
    def test_timeout(self):
        r=self.router('Win+D mode'); a=Key(0x5B,2)
        r.key(a,0); self.assertEqual(r.expire(.3),[a]); self.assertEqual(r.key(Key(0x20,0),.31),[Key(0x20,0)])
    def test_unmapped_f11(self):
        r=self.router('Win+D mode'); a=Key(0x57,0); self.assertEqual(r.key(a,0),[a])
    def test_queue_full_preserves(self):
        r=Router(['F11 mode','Win+D mode','Side X1'],lambda _:False)
        a=Key(0x57,0); self.assertEqual(r.key(a,0),[a])
        w,d=Key(0x5B,2),Key(0x20,0); self.assertEqual(r.key(w,0),[]); self.assertEqual(r.key(d,.01),[w,d]); self.assertEqual(r.mouse(Mouse(0x40)),Mouse(0x40))
    def test_mouse_combined(self):
        r=self.router('Side X1'); self.assertEqual(r.mouse(Mouse(0x41,x=8)),Mouse(1,x=8)); self.assertIsNone(r.mouse(Mouse(0x80))); self.assertEqual(self.fired,['Side X1'])
    def test_wheel(self):
        r=self.router('Thumb left'); self.assertIsNone(r.mouse(Mouse(0x800,rolling=-120))); self.assertEqual(r.mouse(Mouse(0x800,rolling=120)),Mouse(0x800,rolling=120))
    def test_unmapped(self):
        r=self.router('Side X1'); m=Mouse(1,x=3); self.assertEqual(r.mouse(m),m)
    def test_target(self):
        self.assertTrue(TARGET.search(r'HID\VID_32c2&PID_0066&MI_00')); self.assertFalse(TARGET.search(r'HID\VID_32c2&PID_00660')); self.assertFalse(TARGET.search(r'HID\VID_1234&PID_0066'))
    def test_struct_sizes(self): self.assertEqual(ctypes.sizeof(KeyStroke),8); self.assertEqual(ctypes.sizeof(MouseStroke),20)

if __name__=='__main__': unittest.main()
