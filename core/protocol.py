import hid
import time

VID = 0x32C2
PID = 0x0066

REPORT_ID = 0xB5
USAGE_PAGE = 0xFFB5


class MouseProtocol:

    def __init__(self):
        self.device = None

    def connect(self):

        for interface in hid.enumerate(VID, PID):

            if interface["usage_page"] == USAGE_PAGE:

                self.device = hid.device()
                self.device.open_path(interface["path"])

                print("Mouse connected successfully.")
                return

        raise RuntimeError("Vendor interface not found.")

    def query_status(self):

        packet = [
            REPORT_ID, 0x01,
            0x00, 0x00, 0x00,
            0x00, 0x00, 0x00
        ]

        print("TX:", bytes(packet).hex(" ").upper())

        written = self.device.write(packet)
        print("Bytes written:", written)

        deadline = time.monotonic() + 3

        while time.monotonic() < deadline:

            response = self.device.read(8, 500)

            if not response:
                continue

            print("RX:", bytes(response).hex(" ").upper())
            print("Decimal:", response)

            if (
                len(response) == 8
                and response[0] == REPORT_ID
                and response[1] == 0x01
            ):
                return response

        print("No matching status response.")
        return None

    def close(self):

        if self.device is not None:
            self.device.close()


if __name__ == "__main__":

    mouse = MouseProtocol()

    try:
        mouse.connect()
        response = mouse.query_status()

        if response:
            print("\nPossible battery level:",
                  response[3], "%")

    finally:
        mouse.close()