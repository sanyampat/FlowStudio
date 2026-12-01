import hid
from datetime import datetime

VID = 0x32C2
PID = 0x0066

USAGE_PAGE = 0xFFB5
USAGE = 0x0001


def find_vendor_interface():

    for device in hid.enumerate(VID, PID):

        if (
            device["usage_page"] == USAGE_PAGE
            and device["usage"] == USAGE
        ):
            return device

    return None


def monitor():

    interface = find_vendor_interface()

    if interface is None:
        print("Vendor interface not found.")
        return

    print("Vendor interface detected!")
    print(f"Path: {interface['path']}")

    device = hid.device()

    try:
        device.open_path(interface["path"])

        print("\nConnected successfully!")
        print("Listening for HID reports...")
        print("Press Ctrl+C to stop.\n")

        while True:

            data = device.read(1024, 500)

            if data:
                timestamp = datetime.now().strftime(
                    "%H:%M:%S.%f"
                )[:-3]

                hex_data = " ".join(
                    f"{byte:02X}" for byte in data
                )

                print(
                    f"[{timestamp}] "
                    f"Length: {len(data)} | "
                    f"Data: {hex_data}"
                )

    except KeyboardInterrupt:
        print("\nMonitoring stopped.")

    except OSError as error:
        print(f"HID Error: {error}")

    finally:
        device.close()


if __name__ == "__main__":
    monitor()