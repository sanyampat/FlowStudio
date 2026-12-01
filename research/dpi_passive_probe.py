"""FLOW Studio: passive DPI notification validation (no HID writes)."""
import json
import time
from datetime import datetime, timezone
from pathlib import Path

import hid

VID, PID = 0x32C2, 0x0066
STAGES = {
    0: ("RED", 400),
    1: ("GREEN", 800),
    2: ("BLUE", 1600),
    3: ("YELLOW GREEN", 2400),
    4: ("CYAN", 3200),
}


def utc():
    return datetime.now(timezone.utc).isoformat()


def decode(packet):
    if len(packet) != 8 or packet[0] != 0xB5:
        return "other", None
    if packet[1] == 0x66 and packet[7] in STAGES:
        return "dpi_event", packet[7]
    if packet[1] == 0x67:
        return "notification_67", None
    if packet[1] == 0x01:
        return "status_ignored_for_dpi", None
    return "other", None


def main():
    matches = [
        d for d in hid.enumerate(VID, PID)
        if d.get("usage_page") == 0xFFB5 and d.get("usage") == 1
    ]
    if len(matches) != 1:
        raise SystemExit(f"Expected exactly one vendor collection; found {len(matches)}.")
    dev = hid.device()
    output = Path(f"dpi_passive_{datetime.now():%Y%m%d_%H%M%S_%f}.jsonl")
    stage = None
    try:
        dev.open_path(matches[0]["path"])
        with output.open("x", encoding="utf-8") as log:
            def record(**fields):
                log.write(json.dumps({"utc": utc(), **fields}) + "\n")
                log.flush()

            print("Draining queued reports. Do not touch the mouse yet.")
            deadline = time.monotonic() + 1.5
            while time.monotonic() < deadline:
                packet = dev.read(8, 100)
                if packet:
                    record(kind="drained", packet=bytes(packet).hex(" ").upper())
            record(kind="ready", stage=None)
            print("READY: current stage unknown. Press DPI once, then cycle twice.")
            print("No commands are sent. Ctrl+C stops the capture.")
            while True:
                packet = dev.read(8, 250)
                if not packet:
                    continue
                kind, value = decode(packet)
                if kind == "dpi_event":
                    stage = value
                    color, nominal = STAGES[stage]
                    print(f"DPI stage {stage}: {color} (candidate {nominal} DPI)")
                elif kind == "notification_67":
                    print(f"0x67 received; retaining last observed stage: {stage}")
                record(kind=kind, packet=bytes(packet).hex(" ").upper(),
                       last_observed_stage=stage)
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        dev.close()
        if output.exists():
            print(f"Saved {output.resolve()}")


if __name__ == "__main__":
    main()
