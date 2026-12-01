import unittest
from core.filter_session import FilterSession, Calibration, GET_FILTER, SET_FILTER
from core.input_policy import Key, Mouse

IDENTITIES={3:r'HID\VID_32C2&PID_0066&MI_00',14:r'HID\VID_32C2&PID_0066&MI_01&Col01'}
class FakeIO:
    def __init__(self, mode='unavailable'):
        self.mode=mode; self.masks={}; self.sets=[]; self.ids=dict(IDENTITIES)
    def identify(self, slot): return self.ids.get(slot,'')
    def call(self, slot, command, incoming=None, outgoing=None):
        if command==SET_FILTER:
            self.sets.append((slot,incoming.value))
            if self.mode=='set_error': return False,5,0
            self.masks[slot]=incoming.value
            return True,0,0
        if command==GET_FILTER:
            if self.mode=='get_error': return False,5,0
            if self.mode=='unavailable': return True,0,0
            if self.mode=='short': return True,0,1
            outgoing.value=0 if self.mode=='mismatch' else self.masks.get(slot,0)
            return True,0,2
        raise AssertionError('Unexpected IOCTL')
class LiveTests(unittest.TestCase):
    def make(self, mode='unavailable'):
        io=FakeIO(mode); return FilterSession(None,IDENTITIES,io),io
    def test_unavailable_readback_provisional(self):
        s,io=self.make(); s.prepare(); self.assertFalse(s.apply(3,0xffff)); self.assertEqual(io.sets,[(3,0xffff)]); self.assertFalse(s.clear(3)); self.assertEqual(io.masks[3],0)
    def test_readback_verified(self):
        s,io=self.make('normal'); s.prepare(); self.assertTrue(s.apply(14,0x800)); self.assertTrue(s.clear(14))
    def test_failed_set(self):
        s,io=self.make('set_error');
        with self.assertRaisesRegex(RuntimeError,'SET filter failed'): s.apply(3,0xffff)
    def test_get_error(self):
        s,io=self.make('get_error')
        with self.assertRaisesRegex(RuntimeError,'GET filter failed'): s.prepare()
        self.assertEqual(io.sets,[])
    def test_short_get(self):
        s,io=self.make('short')
        with self.assertRaisesRegex(RuntimeError,'Invalid GET'): s.prepare()
    def test_readback_mismatch(self):
        s,io=self.make('mismatch')
        with self.assertRaisesRegex(RuntimeError,'Filter mismatch'): s.apply(3,0xffff)
    def test_existing_filter(self):
        s,io=self.make('normal'); io.masks[3]=1
        with self.assertRaisesRegex(RuntimeError,'Existing filter'): s.prepare()
    def test_other_slot_never_filtered(self):
        s,io=self.make()
        with self.assertRaisesRegex(RuntimeError,'Unverified'): s.apply(2,0xffff)
        self.assertEqual(io.sets,[])
    def test_changed_identity_never_filtered(self):
        s,io=self.make(); io.ids[3]='other'
        with self.assertRaisesRegex(RuntimeError,'Unverified'): s.apply(3,0xffff)
        self.assertEqual(io.sets,[])
    def test_both_required_and_chord_released(self):
        c=Calibration([3,14]); self.assertFalse(c.observe(14,Mouse(0x800,rolling=120)))
        for k in (Key(0x5b,2),Key(0x20,0),Key(0x20,1)): self.assertFalse(c.observe(3,k))
        self.assertTrue(c.observe(3,Key(0x5b,3)))
    def test_mouse_pair_and_no_movement_only(self):
        c=Calibration([14]); self.assertFalse(c.observe(14,Mouse(0,x=3)))
        self.assertFalse(c.observe(14,Mouse(0x40))); self.assertTrue(c.observe(14,Mouse(0x80)))
    def test_release_only_not_enough(self):
        c=Calibration([3]); self.assertFalse(c.observe(3,Key(0x57,1)))
    def test_unexpected_slot(self):
        c=Calibration([3]);
        with self.assertRaises(ValueError): c.observe(2,Key(0x57,0))

if __name__=='__main__': unittest.main()
