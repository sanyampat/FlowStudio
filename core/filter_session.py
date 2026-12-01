"""Exact-target filter activation and passthrough calibration.

The private context layout is used only for the previously verified x64 DLL.
A successful SET with no GET data is provisional until live input is received
and forwarded. No global hook or filter fallback.
"""
import ctypes as C
import hashlib
import struct
from .interception import ROOT, TARGET
from .filter_diag import DirectIO, EXPECTED_SHA256, GET_FILTER, SET_FILTER
from .input_policy import Key, Mouse

KEY_FILTER = 0xFFFF  # documented ALL; matches the successful AHI path

class FilterSession:
    def __init__(self, driver, identities, io=None):
        self.driver = driver
        self.identities = dict(identities)
        if io is None:
            path = ROOT / 'driver' / 'x64' / 'interception.dll'
            if struct.calcsize('P') != 8 or not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != EXPECTED_SHA256:
                raise RuntimeError('This filter compatibility patch requires the previously verified x64 Interception DLL.')
            io = DirectIO(driver)
        self.io = io

    def check_identity(self, slot):
        expected = self.identities.get(slot)
        if not expected or not TARGET.search(expected) or self.io.identify(slot) != expected:
            raise RuntimeError(f'Unverified receiver slot {slot}; no filter requested.')

    def read(self, slot):
        value = C.c_ushort(0xA5A5)
        ok, error, n = self.io.call(slot, GET_FILTER, outgoing=value)
        if not ok:
            raise RuntimeError(f'GET filter failed on slot {slot}: Win32={error}.')
        if n == 0:
            return None
        if n != C.sizeof(value):
            raise RuntimeError(f'Invalid GET response length on slot {slot}: {n}.')
        return value.value

    def prepare(self):
        for slot in self.identities:
            self.check_identity(slot)
            if self.read(slot) not in (0, None):
                raise RuntimeError(f'Existing filter detected on slot {slot}; close other remappers.')

    def apply(self, slot, mask):
        if not 0 < mask <= 0xFFFF:
            raise ValueError('Invalid activation mask.')
        self.check_identity(slot)
        ok, error, n = self.io.call(slot, SET_FILTER, incoming=C.c_ushort(mask))
        if not ok:
            raise RuntimeError(f'SET filter failed on slot {slot}: Win32={error}.')
        actual = self.read(slot)
        if actual is not None and actual != mask:
            raise RuntimeError(f'Filter mismatch on slot {slot}: requested=0x{mask:04X}, actual=0x{actual:04X}.')
        return actual is not None

    def clear(self, slot):
        if slot not in self.identities:
            raise ValueError('Refusing cleanup on an unrelated slot.')
        ok, error, n = self.io.call(slot, SET_FILTER, incoming=C.c_ushort(0))
        if not ok:
            raise RuntimeError(f'Filter reset failed on slot {slot}: Win32={error}.')
        actual = self.read(slot)
        if actual not in (0, None):
            raise RuntimeError(f'Filter reset mismatch on slot {slot}: 0x{actual:04X}.')
        return actual is not None

class Calibration:
    """Require a forwarded press/release or wheel event from every active slot."""
    def __init__(self, slots):
        self.slots = frozenset(slots)
        self.seen = set()
        self.held = {slot:set() for slot in self.slots}

    def observe(self, slot, event):
        if slot not in self.slots:
            raise ValueError('Unexpected calibration source.')
        held = self.held[slot]
        if isinstance(event, Key):
            ident = (event.code, event.state & 6)
            if event.state & 1:
                if ident in held:
                    self.seen.add(slot)
                held.discard(ident)
            else:
                held.add(ident)
        elif isinstance(event, Mouse):
            for bit in (1,4,16,64,256):
                if event.state & bit:
                    held.add(bit)
                if event.state & (bit << 1):
                    if bit in held:
                        self.seen.add(slot)
                    held.discard(bit)
            if event.state & 0xC00 and event.rolling:
                self.seen.add(slot)
        return self.ready

    @property
    def ready(self):
        return self.seen == self.slots and not any(self.held.values())
