import hid
VID, PID = 0x32C2, 0x0066

def scan():
    return hid.enumerate(VID,PID)
