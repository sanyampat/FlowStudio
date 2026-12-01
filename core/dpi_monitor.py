"""Event-driven DPI monitoring for the verified XS Flow vendor collection.
One handle owns both notifications and optional known status requests.
"""
from dataclasses import dataclass
from datetime import datetime, timezone
import time
from core.telemetry import VID, PID, vendor_path, STATUS_REQUEST, parse_status

STAGES = (("Red",400,"#ef4444"),("Green",800,"#22c55e"),
          ("Blue",1600,"#60a5fa"),("Yellow green",2400,"#a3e635"),
          ("Cyan",3200,"#22d3ee"))

@dataclass(frozen=True)
class DPIEvent:
    stage: int
    raw: bytes
    received: datetime
    def to_dict(self):
        color, dpi, _ = STAGES[self.stage]
        return dict(stage=self.stage, color=color, nominal_dpi_inferred=dpi,
                    received_utc=self.received.isoformat(), raw=self.raw.hex(' ').upper())


def decode(data, received=None):
    raw = bytes(data)
    if len(raw) != 8 or raw[:2] != b'\xb5\x66' or raw[7] >= len(STAGES):
        return None
    return DPIEvent(raw[7], raw, received or datetime.now(timezone.utc))


def monitor(path, stop, request, emit, hid_module=None, clock=time.monotonic):
    """Emit (kind,value) to caller; no Qt or input hooks. Request is an Event.
    No writes unless request is set after READY. At most one status query in flight.
    """
    if hid_module is None:
        import hid as hid_module
    if vendor_path(hid_module.enumerate(VID, PID)) != path or path is None:
        raise RuntimeError('Unique Amkette vendor collection no longer matches')
    dev = hid_module.device()
    try:
        dev.open_path(path)
        # Discard reports queued prior to this monitoring session.
        deadline = clock() + 1.5
        while not stop.is_set() and clock() < deadline:
            dev.read(8,100)
        if stop.is_set(): return
        emit('ready',None)
        pending = None
        previous = None
        while not stop.is_set():
            if pending is None and request.is_set():
                request.clear()
                if vendor_path(hid_module.enumerate(VID, PID)) != path:
                    raise RuntimeError('Vendor collection changed')
                if dev.write(STATUS_REQUEST) != len(STATUS_REQUEST):
                    raise OSError('Incomplete status request write')
                pending = clock() + 2
            data = bytes(dev.read(8,100))
            if stop.is_set(): break
            event = decode(data)
            if event is not None and event.stage != previous:
                previous = event.stage
                emit('dpi',event)
            if pending is not None:
                if len(data)==8 and data[:2]==STATUS_REQUEST[:2]:
                    emit('status',parse_status(data)); pending=None
                elif clock() >= pending:
                    emit('status_error','No matching B5 01 response'); pending=None
    finally:
        dev.close()
