"""FLOW Studio diagnostic for the supplied Interception 1.0.1 x64 DLL.
Default: read-only filter queries. --test: brief exact-target set/get/reset.
No global filters, firmware writes, or driver/registry changes.
"""
import argparse
import ctypes as C
from ctypes import wintypes as W
import hashlib
import os
import struct
from .interception import Driver, verify_receiver, ROOT

EXPECTED_SHA256 = 'ab88164c11b1b48488772d4c3bfaa4509d5b0ae9dbc5a691dc4f96f0260443c8'
GET_FILTER = 0x222020
SET_FILTER = 0x222010
GET_HARDWARE_ID = 0x222200

class Entry(C.Structure):
    _fields_ = [('handle', W.HANDLE), ('event', W.HANDLE)]

class DirectIO:
    def __init__(self, driver):
        self.driver = driver
        # Private layout checked against the supplied x64 DLL; hash guard in main.
        self.entries = C.cast(driver.ctx, C.POINTER(Entry))
        self.io = C.WinDLL('kernel32', use_last_error=True).DeviceIoControl
        self.io.argtypes = [W.HANDLE, W.DWORD, C.c_void_p, W.DWORD,
                            C.c_void_p, W.DWORD, C.POINTER(W.DWORD), C.c_void_p]
        self.io.restype = W.BOOL

    def call(self, slot, command, incoming=None, outgoing=None):
        if not 1 <= slot <= 20:
            raise ValueError('Invalid slot')
        handle = self.entries[slot - 1].handle
        if handle in (None, 0, C.c_void_p(-1).value):
            raise RuntimeError('Invalid device handle')
        count = W.DWORD()
        C.set_last_error(0)
        ok = self.io(handle, command,
                     C.byref(incoming) if incoming is not None else None,
                     C.sizeof(incoming) if incoming is not None else 0,
                     C.byref(outgoing) if outgoing is not None else None,
                     C.sizeof(outgoing) if outgoing is not None else 0,
                     C.byref(count), None)
        error = C.get_last_error() if not ok else 0
        return bool(ok), error, count.value

    def identify(self, slot):
        buf = C.create_string_buffer(4096)
        ok, error, n = self.call(slot, GET_HARDWARE_ID, outgoing=buf)
        if not ok or not 0 < n <= len(buf) or n % 2:
            raise RuntimeError(f'Direct hardware-ID check failed: slot={slot}, error={error}, bytes={n}')
        ident = buf.raw[:n].decode('utf-16-le', errors='replace').rstrip('\0')
        if ident != self.driver.identity(slot):
            raise RuntimeError('Handle identity mismatch; no filters will be set.')
        return ident

    def get(self, slot, label):
        value = C.c_ushort(0xA5A5)
        ok, error, n = self.call(slot, GET_FILTER, outgoing=value)
        valid = ok and n == C.sizeof(value)
        shown = f'0x{value.value:04X}' if valid else 'UNAVAILABLE'
        print(f'{label} slot {slot}: ok={ok} error={error} bytes={n} mask={shown}', flush=True)
        return value.value if valid else None

    def set(self, slot, mask, label):
        ok, error, n = self.call(slot, SET_FILTER, incoming=C.c_ushort(mask))
        print(f'{label} slot {slot}: requested=0x{mask:04X} ok={ok} error={error} bytes={n}', flush=True)
        return ok


def test_slot(d, direct, slot, mask, expected_identity):
    if direct.identify(slot) != expected_identity:
        raise RuntimeError('Receiver identity changed; aborting.')
    if direct.get(slot, 'Before test GET') != 0:
        print('SKIP: initial filter is not confirmed zero.')
        return
    # No intentional delay with a nonzero mask. Clear in finally even on error.
    try:
        ok = direct.set(slot, mask, 'TEST SET')
        actual = direct.get(slot, 'TEST GET')
        print('Test result:', 'PASS' if ok and actual == mask else 'FAIL')
    finally:
        cleared = direct.set(slot, 0, 'CLEANUP SET')
        zero = direct.get(slot, 'CLEANUP GET')
        if not cleared or zero != 0:
            raise RuntimeError('Cleanup not verified. Closing driver context; do not enable FLOW Studio.')
        # Forward any input that arrived during the brief probe, unchanged.
        for _ in range(128):
            pending = d.wait(0)
            if not pending:
                break
            event = d.receive(pending)
            if event is None:
                raise RuntimeError('Pending input read failed; closing context.')
            d.send(pending, event)
        else:
            raise RuntimeError('Pending input drain limit reached; closing context.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--test', action='store_true', help='Briefly test only the Amkette keyboard and X1 mouse filter, then clear.')
    args = parser.parse_args()
    if os.name != 'nt' or struct.calcsize('P') != 8:
        raise SystemExit('This diagnostic requires 64-bit Python on Windows.')
    path = ROOT / 'driver' / 'x64' / 'interception.dll'
    if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != EXPECTED_SHA256:
        raise SystemExit('DLL differs from the supplied archive. No private handle access or filter tests performed.')
    print('FLOW Studio filter diagnostic; DLL layout matched.', flush=True)
    d = None
    try:
        verify_receiver()
        d = Driver()
        k, m, ids = d.targets()
        direct = DirectIO(d)
        initial = {}
        for slot in (k, m):
            if direct.identify(slot) != ids[slot]:
                raise RuntimeError('Receiver identity changed.')
            print(f'Verified Amkette slot {slot} ({"keyboard" if slot == k else "mouse"}).', flush=True)
            initial[slot] = direct.get(slot, 'Initial GET')
            print(f'Public DLL GET slot {slot}: 0x{d._get_filter(d.ctx,slot):04X}', flush=True)
        if not args.test:
            print('Read-only mode: no filters changed.')
            return
        if any(value != 0 for value in initial.values()):
            print('Skipping filter tests: initial masks are not both confirmed zero.')
            return
        print('Brief exact-target tests; leave keyboard and mouse untouched until done.', flush=True)
        test_slot(d, direct, k, 0x0003, ids[k])
        test_slot(d, direct, m, 0x00C0, ids[m])
        print('Tests finished. Filters cleared and verified.', flush=True)
    except Exception as exc:
        print('DIAGNOSTIC STOP:', exc, flush=True)
        raise SystemExit(1)
    finally:
        if d is not None:
            d.close()

if __name__ == '__main__':
    main()
