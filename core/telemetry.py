"""Receiver telemetry. No input hooks, settings writes, or arbitrary HID commands.
The only output report is the previously observed B5 01 status request.
"""
from collections import deque
from dataclasses import dataclass
from datetime import datetime, timezone
import json
from pathlib import Path
import time

VID, PID = 0x32C2, 0x0066
STATUS_REQUEST = bytes.fromhex('B5 01 00 00 00 00 00 00')
INTERVALS = (15, 30, 60, 120)
DEFAULT_SETTINGS = {'interval_seconds': 60, 'dpi_note': 0, 'mode_note': 'Unknown'}
MODES = ('Unknown', 'F11', 'Win+D')


def vendor_path(devices):
    """Refuse ambiguous receivers or nonvendor collections."""
    matches = [d.get('path') for d in devices if
               (d.get('vendor_id'), d.get('product_id'), d.get('usage_page'), d.get('usage'))
               == (VID, PID, 0xFFB5, 1)]
    if len(matches) == 1 and isinstance(matches[0], bytes) and matches[0]:
        return matches[0]
    return None


@dataclass(frozen=True)
class Sample:
    raw: bytes
    received: datetime

    @property
    def candidate_percent(self):
        return self.raw[3] if self.raw[3] <= 100 else None

    @property
    def raw_hex(self):
        return self.raw.hex(' ').upper()

    def to_dict(self):
        return {'received_utc': self.received.isoformat(), 'raw': self.raw_hex,
                'candidate_percent_unverified': self.candidate_percent}


def parse_status(data, received=None):
    raw = bytes(data)
    if len(raw) != 8 or raw[:2] != STATUS_REQUEST[:2]:
        raise ValueError('Not a matching 8-byte B5 01 status response')
    return Sample(raw, received or datetime.now(timezone.utc))


def query_status(path, hid_module=None, timeout=2.0, clock=time.monotonic):
    """Open a fresh verified collection, send one known query, close in finally.
    Read deadline is bounded; native open/write latency depends on Windows/HIDAPI.
    No retries or setting-change commands.
    """
    if hid_module is None:
        import hid as hid_module
    if not isinstance(path, bytes) or not path or vendor_path(hid_module.enumerate(VID, PID)) != path:
        raise RuntimeError('Unique Amkette vendor collection no longer matches')
    dev = hid_module.device()
    try:
        dev.open_path(path)
        if dev.write(STATUS_REQUEST) != len(STATUS_REQUEST):
            raise OSError('Incomplete status request write')
        deadline = clock() + timeout
        while True:
            remaining = deadline - clock()
            if remaining <= 0:
                raise TimeoutError('No matching B5 01 response')
            data = dev.read(8, max(1, min(200, int(remaining * 1000))))
            if len(data) == 8 and bytes(data[:2]) == STATUS_REQUEST[:2]:
                return parse_status(data)
    finally:
        dev.close()


def validate_settings(data):
    if not isinstance(data, dict):
        raise ValueError('Hardware preferences must be an object')
    interval = data.get('interval_seconds', 60)
    dpi = data.get('dpi_note', 0)
    mode = data.get('mode_note', 'Unknown')
    if type(interval) is not int or interval not in INTERVALS:
        raise ValueError('Invalid polling interval')
    if type(dpi) is not int or not 0 <= dpi <= 3200:
        raise ValueError('Invalid DPI note (0–3200)')
    if mode not in MODES:
        raise ValueError('Invalid mode note')
    return {'interval_seconds': interval, 'dpi_note': dpi, 'mode_note': mode}


def load_settings(path):
    path = Path(path)
    return validate_settings(json.loads(path.read_text(encoding='utf-8'))) if path.exists() else DEFAULT_SETTINGS.copy()


def save_settings(path, data):
    path = Path(path)
    data = validate_settings(data)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(data, indent=2), encoding='utf-8')
    tmp.replace(path)


class TelemetryState:
    """GUI-thread state. Ignore completed work from disconnected/replaced devices."""
    def __init__(self):
        self.path = None
        self.generation = 0
        self.history = deque(maxlen=60)
        self.error = None
        self.repeats = 0

    def observe(self, devices):
        path = vendor_path(devices)
        if path != self.path:
            self.path = path
            self.generation += 1
            self.history.clear()
            self.error = None
            self.repeats = 0
            return True
        return False

    def complete(self, generation, sample=None, error=None):
        if generation != self.generation or self.path is None:
            return False
        self.error = error
        if sample is not None:
            candidate = sample.candidate_percent
            if self.history and candidate is not None and self.history[-1].candidate_percent == candidate:
                self.repeats += 1
            else:
                self.repeats = 1 if candidate is not None else 0
            self.history.append(sample)
        return True

    @property
    def latest(self):
        return self.history[-1] if self.history else None
