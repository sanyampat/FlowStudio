import time
import json

from core.device_detector import DeviceDetector


def main():

    detector = DeviceDetector()

    print("=" * 60)
    print("FLOW STUDIO - Hardware Discovery")
    print("=" * 60)

    input("\nRemove the USB dongle and press Enter...")

    before = detector.scan()
    before_paths = {d["path"] for d in before}

    print(f"Found {len(before)} HID interfaces.")

    input("\nReconnect the USB dongle and press Enter...")

    time.sleep(3)

    after = detector.scan()

    new_devices = [
        device for device in after
        if device["path"] not in before_paths
    ]

    if not new_devices:
        print("No new HID devices detected.")
        return

    print(f"\nDetected {len(new_devices)} new interfaces!\n")

    detector.display(new_devices)

    with open("detected_devices.json", "w") as f:
        json.dump(new_devices, f, indent=4)

    print("\nResults saved to detected_devices.json")


if __name__ == "__main__":
    main()
    