import hid
import time
import json

VID = 0x32C2
PID = 0x0066
REPORT_ID = 0xB5

COMMANDS = {
    0x01: "Battery / Status",
    0x04: "Device State",
    0x20: "Firmware Identity",
    0x23: "OEM Information",
    0x29: "Device Identity A",
    0x2A: "Capability Mask",
    0x2B: "Level Parameter",
    0x2C: "Device Identity B",
    0x2D: "Device Identity C",
    0x2E: "Device Identity D",
}


def connect():

    for interface in hid.enumerate(VID, PID):

        if (
            interface["usage_page"] == 0xFFB5
            and interface["usage"] == 0x01
        ):

            device = hid.device()
            device.open_path(interface["path"])
            return device

    raise RuntimeError("Vendor interface not found")


def query(device, cmd):

    packet = [REPORT_ID, cmd, 0, 0, 0, 0, 0, 0]

    print("\nTX:", bytes(packet).hex(" ").upper())

    written = device.write(packet)

    if written != len(packet):
        print("Incomplete write:", written)
        return []

    responses = []
    deadline = time.monotonic() + 2

    while time.monotonic() < deadline:

        data = device.read(8, 200)

        if not data:
            continue

        print("RX:", bytes(data).hex(" ").upper())

        if len(data) == 8 and data[0] == REPORT_ID:
            if data[1] == cmd:
                responses.append(list(data))

    return responses


def main():

    device = connect()
    results = {}

    print("FLOW Studio - Protocol Explorer")

    try:

        for cmd, name in COMMANDS.items():

            print("\n" + "=" * 50)
            print(f"Command: 0x{cmd:02X} - {name}")

            responses = query(device, cmd)

            results[f"0x{cmd:02X}"] = {
                "name": name,
                "responses": responses
            }

            if not responses:
                print("No matching response.")

            time.sleep(0.3)

    finally:

        device.close()

        with open("protocol_dump.json", "w") as f:
            json.dump(results, f, indent=4)

        print("\nSaved to protocol_dump.json")


if __name__ == "__main__":
    main()