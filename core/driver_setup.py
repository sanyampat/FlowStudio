"""Verified external Interception library and read-only setup checks."""
import hashlib
import os
import platform
import struct
from pathlib import Path
import tempfile

EXPECTED_SHA256 = 'ab88164c11b1b48488772d4c3bfaa4509d5b0ae9dbc5a691dc4f96f0260443c8'
OFFICIAL_URL = 'https://github.com/oblitum/Interception/releases/tag/v1.0.1'
DLL_SIZE = 11264


def external_dll(data_dir=None):
    base = Path(data_dir) if data_dir is not None else Path(os.environ.get('LOCALAPPDATA', str(Path.home()))) / 'FlowStudio'
    return (base / 'driver' / 'x64' / 'interception.dll').resolve()


def verify_bytes(data):
    if len(data) != DLL_SIZE or hashlib.sha256(data).hexdigest() != EXPECTED_SHA256:
        raise ValueError('Not the exact supported Interception v1.0.1 x64 DLL. Obtain library/x64/interception.dll from the official release.')
    return data


def verified_bytes(path):
    # Bound read; never load user-selected code before checking its digest.
    with Path(path).open('rb') as stream:
        return verify_bytes(stream.read(DLL_SIZE + 1))


def require_dll(data_dir=None):
    path = external_dll(data_dir)
    try:
        verified_bytes(path)
    except (OSError, ValueError) as exc:
        raise RuntimeError('External Interception DLL missing or invalid. Open Settings > Driver setup. See SETUP_DRIVER.md.') from exc
    return path


def dll_ready(data_dir=None):
    try:
        require_dll(data_dir)
        return True
    except (OSError, RuntimeError):
        return False


def import_dll(source, data_dir=None):
    return import_verified_bytes(verified_bytes(source), data_dir)


def import_verified_bytes(data, data_dir=None):
    data = verify_bytes(data)
    target = external_dll(data_dir)
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix='.interception-', suffix='.tmp', dir=target.parent)
    try:
        with os.fdopen(fd, 'wb') as out:
            out.write(data); out.flush(); os.fsync(out.fileno())
        os.replace(name, target)
    finally:
        if os.path.exists(name): os.unlink(name)
    return target


def setup_verified(data_dir):
    import json
    from .driver_install import has_pending
    if has_pending(data_dir): return False
    try:
        return dll_ready(data_dir) and json.loads((Path(data_dir)/'driver_setup.json').read_text(encoding='utf-8')) == {'sha256':EXPECTED_SHA256,'verified':True}
    except (OSError, ValueError):
        return False


def mark_verified(data_dir):
    from app_settings import atomic_json
    require_dll(data_dir)
    from .driver_install import pending_state, pending_path
    state = pending_state(data_dir)
    if state not in ('none','restarted'): raise RuntimeError('Restart and recheck the driver first.')
    atomic_json(Path(data_dir)/'driver_setup.json', {'sha256':EXPECTED_SHA256,'verified':True})
    if state == 'restarted': pending_path(data_dir).unlink()


def probe_receiver():
    """Exit code protocol for isolated read-only child process; no raw IDs."""
    if os.name != 'nt' or struct.calcsize('P') != 8 or platform.machine().upper() not in ('AMD64','X86_64'): return 5
    from .driver_install import pending_state
    state = pending_state()
    if state == 'waiting': return 6
    if state == 'unknown': return 7
    if not dll_ready(): return 2
    from .interception import Driver, verify_receiver
    try:
        verify_receiver()
    except Exception:
        return 3
    driver = None
    try:
        driver = Driver(); driver.targets()
        return 0
    except Exception:
        return 4
    finally:
        if driver is not None: driver.close()
