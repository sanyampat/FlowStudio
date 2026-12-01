"""Read standard BLE battery characteristic. Optional: python -m pip install bleak."""
import argparse, asyncio, json
from datetime import datetime, timezone
from pathlib import Path
BATTERY='00002a19-0000-1000-8000-00805f9b34fb'
SERVICE='0000180f-0000-1000-8000-00805f9b34fb'

async def run(label):
    from bleak import BleakScanner, BleakClient
    print('Scanning nearby BLE devices; wake the paired mouse in Bluetooth mode.')
    devices=await BleakScanner.discover(timeout=10)
    if not devices:
        print('No advertising devices. A connected mouse may not advertise; no conclusion about battery support.'); return
    for i,d in enumerate(devices): print(f'{i}: {d.name or "Unnamed"} [{d.address}]')
    selected=input('Select the mouse index (Enter to cancel): ').strip()
    if not selected: return
    try: index=int(selected)
    except ValueError: raise SystemExit('Invalid index')
    if not 0<=index<len(devices): raise SystemExit('Invalid index')
    device=devices[index]
    record={'utc':datetime.now(timezone.utc).isoformat(),'device_name':device.name,'label':label,'services':[]}
    async with BleakClient(device,timeout=15) as client:
        for service in client.services:
            print('Service:',service.uuid)
            record['services'].append(service.uuid)
        service=client.services.get_service(SERVICE)
        char=service.get_characteristic(BATTERY) if service else None
        if char is None: print('Standard battery characteristic not exposed in this session.')
        else:
            data=bytes(await asyncio.wait_for(client.read_gatt_char(char),10))
            record['battery_hex']=data.hex(' ')
            record['battery_percent']=data[0] if len(data)==1 and data[0]<=100 else None
            print('Reported battery:',record['battery_percent'])
    path=Path('research')/('capture_ble_'+datetime.now().strftime('%Y%m%d_%H%M%S_%f')+'.json')
    path.parent.mkdir(exist_ok=True); path.write_text(json.dumps(record,indent=2),encoding='utf-8'); print('Saved',path)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__); parser.add_argument('--label',default=''); args=parser.parse_args()
    asyncio.run(run(args.label))
