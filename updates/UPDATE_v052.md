# FLOW Studio v0.5.2 — live filter verification

For the existing v0.5.1 installation and the supplied 64-bit Interception DLL.
The user's AHI monitor successfully received events from the target devices,
but the GET_FILTER IOCTL returned success with no output bytes in FLOW Studio.
This update does not assume a zero-byte GET means a zero filter.

Close AutoHotInterception Monitor and all other remappers completely. Close
FLOW Studio, save work, and back up the project before extracting the update
into its root. Keep the separate physical keyboard available. No driver
installation, Windows security settings, or firmware changes are required.

1. Run `python main.py` and select Isolation Test.
2. For an initial test, assign only F11 mode to `text FLOW_MOUSE_TEST` and clear
   other assignments in that test profile. Save. Enable device-specific mode.
3. Click Start and open Notepad. Once the log requests the passthrough test,
   press and release the extra mouse button in F11 mode. The first press is
   forwarded normally; no macro runs. The test times out after 30 seconds.
4. Wait for PASSTHROUGH PASS in Activity / ENGINE ON. Press the mouse button
   again in Notepad. Confirm the macro runs; physical keyboard F11 must not
   trigger it. Stop before editing the profile.
5. If testing a profile with mapped wheel/buttons too, use a mapped control
   on that interface during the same pass-through test. Release all controls.

Ctrl+Alt+F12 or Stop requests cleanup. A reset SET must succeed; if GET still
returns no data, cleanup is reported as requested but readback unavailable.
If input behaves abnormally, stop the engine, close the app, and reboot if
necessary. Do not run other Interception applications at the same time.

Implementation: verified DLL hash/layout, direct IOCTL SET/GET, exact target
identification, full documented keyboard filter, selective mouse masks,
forwarded live press/release or wheel events from each filtered interface
before enabling macros. A successful SET and live capture do not prove all
input paths are supported; real suppression, forwarding and cleanup remain
to be tested on Windows. A successful zero-byte GET is permitted provisionally;
a failed GET, invalid length, real readback mismatch or failed SET aborts.
This uses a private DLL context layout, restricted to the previously verified
binary SHA-256, not a portable public API. No global fallback.

Validation: 31 simulated routing/filter/calibration tests and Python syntax
checks passed in Linux. Actual Windows GUI and driver behaviour not tested.
