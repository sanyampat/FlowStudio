import ctypes
import unittest
from unittest.mock import patch
from core.interception import Driver, KEY_FILTER_DEFINED

class FilterTests(unittest.TestCase):
    def setUp(self):
        # Mock Windows DLL calls; no hardware or filters touched.
        self.d = Driver.__new__(Driver)
        self.d.ctx = 1
        self.selected = []
        self.actual = 0
        def setter(ctx, pred, mask):
            self.selected = [i for i in range(1,21) if pred(i)]
        self.d._set_filter = setter
        self.d._get_filter = lambda ctx, slot: self.actual
        self.errors = patch.multiple(ctypes, create=True,
            set_last_error=lambda n: None, get_last_error=lambda: 0)
        self.errors.start(); self.addCleanup(self.errors.stop)
    def test_defined_mask(self):
        self.actual = KEY_FILTER_DEFINED
        self.d.filter(3, KEY_FILTER_DEFINED)
        self.assertEqual(self.selected,[3])
    def test_mismatch_fails_closed(self):
        with self.assertRaisesRegex(RuntimeError, 'requested=0x007F, actual=0x0000'):
            self.d.filter(3, KEY_FILTER_DEFINED)
    def test_cleanup(self):
        self.d.filter(3,0)
        self.assertEqual(self.selected,[3])
    def test_mouse(self):
        self.actual = 0x400
        self.d.filter(14,0x400)
        self.assertEqual(self.selected,[14])
    def test_invalid_slot(self):
        with self.assertRaises(ValueError): self.d.filter(0, 1)
    def test_callback_not_called(self):
        self.actual=KEY_FILTER_DEFINED
        self.d._set_filter=lambda *args: None
        with self.assertRaisesRegex(RuntimeError,'predicate_matches=\\[\\]'):
            self.d.filter(3,KEY_FILTER_DEFINED)
