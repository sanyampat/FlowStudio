import ctypes
from ctypes import wintypes
import hid

VID = 0x32C2
PID = 0x0066

kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
hid_dll = ctypes.WinDLL("hid", use_last_error=True)


class HIDP_CAPS(ctypes.Structure):

    _fields_ = [
        ("Usage", wintypes.USHORT),
        ("UsagePage", wintypes.USHORT),
        ("InputReportByteLength", wintypes.USHORT),
        ("OutputReportByteLength", wintypes.USHORT),
        ("FeatureReportByteLength", wintypes.USHORT),
        ("Reserved", wintypes.USHORT * 17),
        ("NumberLinkCollectionNodes", wintypes.USHORT),
        ("NumberInputButtonCaps", wintypes.USHORT),
        ("NumberInputValueCaps", wintypes.USHORT),
        ("NumberInputDataIndices", wintypes.USHORT),
        ("NumberOutputButtonCaps", wintypes.USHORT),
        ("NumberOutputValueCaps", wintypes.USHORT),
        ("NumberOutputDataIndices", wintypes.USHORT),
        ("NumberFeatureButtonCaps", wintypes.USHORT),
        ("NumberFeatureValueCaps", wintypes.USHORT),
        ("NumberFeatureDataIndices", wintypes.USHORT),
    ]


kernel32.CreateFileW.argtypes = [
    wintypes.LPCWSTR,
    wintypes.DWORD,
    wintypes.DWORD,
    ctypes.c_void_p,
    wintypes.DWORD,
    wintypes.DWORD,
    wintypes.HANDLE
]

kernel32.CreateFileW.restype = wintypes.HANDLE

kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
kernel32.CloseHandle.restype = wintypes.BOOL

hid_dll.HidD_GetPreparsedData.argtypes = [
    wintypes.HANDLE,
    ctypes.POINTER(ctypes.c_void_p)
]

hid_dll.HidD_GetPreparsedData.restype = ctypes.c_ubyte

hid_dll.HidP_GetCaps.argtypes = [
    ctypes.c_void_p,
    ctypes.POINTER(HIDP_CAPS)
]

hid_dll.HidP_GetCaps.restype = ctypes.c_long

hid_dll.HidD_FreePreparsedData.argtypes = [
    ctypes.c_void_p
]

hid_dll.HidD_FreePreparsedData.restype = ctypes.c_ubyte


def inspect_device(device):

    path = device["path"]

    if isinstance(path, bytes):
        path = path.decode()

    handle = kernel32.CreateFileW(
        path,
        0,          # Metadata access only
        3,          # Shared read/write
        None,
        3,          # OPEN_EXISTING
        0,
        None
    )

    if handle == ctypes.c_void_p(-1).value:
        print("Unable to open interface.")
        return

    preparsed = ctypes.c_void_p()

    try:

        if not hid_dll.HidD_GetPreparsedData(
            handle, ctypes.byref(preparsed)
        ):
            print("Failed to get preparsed data.")
            return

        caps = HIDP_CAPS()

        status = hid_dll.HidP_GetCaps(
            preparsed,
            ctypes.byref(caps)
        )

        if status != 0x00110000:
            print(f"Error: {status & 0xFFFFFFFF:08X}")
            return

        print("=" * 60)
        print(f"Usage Page : {caps.UsagePage:04X}")
        print(f"Usage      : {caps.Usage:04X}")

        print(f"Input Report Size   : "
              f"{caps.InputReportByteLength}")

        print(f"Output Report Size  : "
              f"{caps.OutputReportByteLength}")

        print(f"Feature Report Size : "
              f"{caps.FeatureReportByteLength}")

        print(f"Input Button Caps   : "
              f"{caps.NumberInputButtonCaps}")

        print(f"Input Value Caps    : "
              f"{caps.NumberInputValueCaps}")

        print(f"Output Value Caps   : "
              f"{caps.NumberOutputValueCaps}")

        print(f"Feature Value Caps  : "
              f"{caps.NumberFeatureValueCaps}")

    finally:

        if preparsed.value:
            hid_dll.HidD_FreePreparsedData(preparsed)

        kernel32.CloseHandle(handle)


if __name__ == "__main__":

    for device in hid.enumerate(VID, PID):

        inspect_device(device)