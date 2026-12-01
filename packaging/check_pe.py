"""Validate local Windows x64 PE architecture; not an authenticity check."""
import struct
import sys
from pathlib import Path


def check(path):
    with Path(path).open('rb') as f:
        if f.read(2) != b'MZ':
            raise ValueError('Not a Windows PE file')
        f.seek(0x3c)
        offset, = struct.unpack('<I', f.read(4))
        f.seek(offset)
        if f.read(4) != b'PE\0\0':
            raise ValueError('Invalid PE header')
        machine, = struct.unpack('<H', f.read(2))
        if machine != 0x8664:
            raise ValueError(f'Expected AMD64 PE, found 0x{machine:04x}')

if __name__ == '__main__':
    check(sys.argv[1]); print('AMD64 PE:', sys.argv[1])
