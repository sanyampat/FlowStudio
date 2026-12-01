import hid


class DeviceDetector:

    USAGES = {
        (0x01, 0x01): "Pointer",
        (0x01, 0x02): "Mouse",
        (0x01, 0x06): "Keyboard",
        (0x01, 0x07): "Keypad",
        (0x0C, 0x01): "Consumer Control"
    }

    def scan(self):
        devices = []

        for device in hid.enumerate():
            page = device["usage_page"]
            usage = device["usage"]

            devices.append({
                "vid": device["vendor_id"],
                "pid": device["product_id"],
                "manufacturer": device["manufacturer_string"],
                "product": device["product_string"],
                "interface": device["interface_number"],
                "usage_page": page,
                "usage": usage,
                "type": self.USAGES.get(
                    (page, usage), "Other"
                ),
                "path": device["path"].decode(
                    errors="replace"
                ) if isinstance(device["path"], bytes)
                else device["path"]
            })

        return devices

    def display(self, devices=None):

        if devices is None:
            devices = self.scan()

        for i, device in enumerate(devices):

            print("=" * 60)
            print(f"Device #{i + 1}")
            print(f"Product      : {device['product']}")
            print(f"Manufacturer : {device['manufacturer']}")
            print(f"VID          : {device['vid']:04X}")
            print(f"PID          : {device['pid']:04X}")
            print(f"Interface    : {device['interface']}")
            print(f"Usage Page   : {device['usage_page']:04X}")
            print(f"Usage        : {device['usage']:04X}")
            print(f"Type         : {device['type']}")
            print(f"Path         : {device['path']}")