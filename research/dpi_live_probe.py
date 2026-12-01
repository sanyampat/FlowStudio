"""FLOW Studio: isolated status and unsolicited HID report capture.
Run with FLOW Studio closed. Only the previously tested status query is sent.
"""
import json
import time
from datetime import datetime, timezone
from pathlib import Path
import hid

VID, PID = 0x32C2, 0x0066
QUERY = bytes.fromhex('B5 01 00 00 00 00 00 00')
COLORS = ('RED', 'GREEN', 'BLUE', 'YELLOW GREEN', 'CYAN', 'RED',
          'GREEN', 'BLUE', 'YELLOW GREEN', 'CYAN', 'RED')


def main():
    matches = [d for d in hid.enumerate(VID, PID)
               if d.get('usage_page') == 0xFFB5 and d.get('usage') == 1]
    if len(matches) != 1:
        raise RuntimeError(f'Expected exactly one vendor collection, found {len(matches)}')
    output = Path.cwd() / ('dpi_live_' + datetime.now().strftime('%Y%m%d_%H%M%S_%f') + '.jsonl')
    dev = hid.device()
    dev.open_path(matches[0]['path'])
    try:
        with output.open('w', encoding='utf-8') as log:
            def record(stage, color, kind, packet=None):
                item = {'utc': datetime.now(timezone.utc).isoformat(),
                        'stage': stage, 'expected_color': color, 'kind': kind}
                if packet is not None:
                    item['packet'] = bytes(packet).hex(' ').upper()
                log.write(json.dumps(item) + '\n')
                log.flush()
                if kind == 'rx':
                    print(item['packet'], flush=True)
            print('Set the physical DPI indicator to RED before starting.')
            print('No configuration writes are made; only B5 01 status requests.')
            for stage, color in enumerate(COLORS):
                instruction = ('Leave the mouse on RED.' if stage == 0 else
                               f'Press the physical DPI button ONCE after Enter. Expected: {color}.')
                input(f'\nStage {stage}: {instruction} Press Enter to begin a 6-second capture: ')
                record(stage, color, 'start')
                start = time.monotonic()
                # Listen without sending queries for the first two seconds.
                next_query = start + 2.0
                while time.monotonic() - start < 6.0:
                    now = time.monotonic()
                    if now >= next_query:
                        count = dev.write(QUERY)
                        if count != len(QUERY):
                            raise OSError(f'Status report write returned {count}')
                        record(stage, color, 'tx', QUERY)
                        next_query = now + 0.5
                    packet = dev.read(8, 50)
                    if packet:
                        record(stage, color, 'rx', packet)
                actual = input(f'Actual LED colour (Enter if {color}): ').strip().upper() or color
                log.write(json.dumps({'stage': stage, 'kind': 'observed_color', 'color': actual}) + '\n')
                log.flush()
    except KeyboardInterrupt:
        print('\nCapture interrupted.')
    finally:
        dev.close()
        print(f'Capture saved to {output}')


if __name__ == '__main__':
    main()
