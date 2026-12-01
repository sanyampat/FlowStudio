"""Offline hardware experiment: known report queries only. Close FLOW Studio first."""
import json
import time
from datetime import datetime, timezone
from pathlib import Path
from core.telemetry import VID, PID, vendor_path

COMMANDS = (0x01,0x04,0x20,0x23,0x29,0x2A,0x2B,0x2C,0x2D,0x2E)


def query(dev, command, timeout=1.5):
    if command not in COMMANDS:
        raise ValueError('Only previously tested queries are allowed')
    # Drain stale queued input, without sending additional reports.
    for _ in range(32):
        if not dev.read(8, 1): break
    packet = bytes([0xB5,command,0,0,0,0,0,0])
    if dev.write(packet) != 8: raise OSError('Incomplete HID write')
    deadline=time.monotonic()+timeout
    while time.monotonic()<deadline:
        raw=bytes(dev.read(8,100))
        if len(raw)==8 and raw[:2]==packet[:2]: return raw.hex(' ').upper()
    return None


def sequence(dev, commands):
    result=[]
    for c in commands:
        raw=query(dev,c)
        result.append({'utc':datetime.now(timezone.utc).isoformat(),'command':f'{c:02X}','response':raw})
        print(f'  {c:02X}: {raw or "timeout"}',flush=True)
        time.sleep(.12)
    return result


def main():
    import argparse, hid
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('test',choices=('order','dpi','battery'))
    parser.add_argument('--label',default='')
    args=parser.parse_args()
    path=vendor_path(hid.enumerate(VID,PID))
    if path is None: raise SystemExit('No unique Amkette vendor collection. Reconnect receiver.')
    print('Close FLOW Studio and any other HID utilities. No undocumented commands will be sent.')
    input('Move mouse to wake it, then press Enter to continue: ')
    d=hid.device(); result={'test':args.test,'label':args.label,'receiver':'32C2:0066','captures':[]}
    out=Path('research') / ('capture_'+args.test+'_'+datetime.now().strftime('%Y%m%d_%H%M%S_%f')+'.json')
    try:
        d.open_path(path)
        if args.test=='order':
            for n,order in enumerate(((0x2D,0x01,0x04,0x01),(0x2E,0x01,0x04,0x01))*3,1):
                result['captures'].append({'trial':n,'reports':sequence(d,order)})
        elif args.test=='battery':
            result['captures'].append({'reports':sequence(d,(1,1,1,1,1))})
        else:
            # Cycle stages physically; don't assume starting DPI or cycle order.
            for i in range(6):
                input('Keep current DPI and press Enter: ' if i==0 else 'Press DPI button ONCE, then Enter: ')
                label=input('Observed DPI/LED (or Enter for unknown): ')
                result['captures'].append({'stage_index':i,'physical_note':label,'reports':sequence(d,COMMANDS*2)})
    except KeyboardInterrupt: print('Stopped; saving completed captures.')
    finally:
        d.close(); out.parent.mkdir(exist_ok=True); out.write_text(json.dumps(result,indent=2),encoding='utf-8'); print('Saved',out)

if __name__=='__main__': main()
