import hid

VID = 0x32C2
PID = 0x0066


def inspect_descriptor():

    devices = hid.enumerate(VID, PID)

    for interface in devices:

        if interface["usage_page"] != 0xFFB5:
            continue

        device = hid.device()

        try:
            device.open_path(interface["path"])

            print("Vendor interface connected.")

            if not hasattr(device, "get_report_descriptor"):
                print("Descriptor API unavailable.")
                return

            descriptor = bytes(
                device.get_report_descriptor()
            )

            print(f"Descriptor length: {len(descriptor)}")
            print("\nHEX DUMP:\n")

            for offset in range(0, len(descriptor), 16):

                chunk = descriptor[offset:offset + 16]

                hex_data = " ".join(
                    f"{byte:02X}" for byte in chunk
                )

                print(f"{offset:04X}: {hex_data}")

            with open("vendor_descriptor.bin", "wb") as f:
                f.write(descriptor)

            print("\nDescriptor saved.")

        except Exception as error:
            print(f"Error: {error}")

        finally:
            device.close()


if __name__ == "__main__":
    inspect_descriptor()