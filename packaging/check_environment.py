import platform
import struct
import sys

if sys.platform != 'win32' or struct.calcsize('P') != 8 or platform.machine().upper() not in ('AMD64', 'X86_64'):
    raise SystemExit('Use native x64 Windows Python.')
print('Python build environment:', sys.version)
