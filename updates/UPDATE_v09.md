# FLOW Studio v0.9 — Hardware dashboard

## Install
This is an incremental patch for a working v0.8 installation. Close FLOW Studio,
AutoHotInterception Monitor, and any vendor HID experiments. Back up your project
and `%LOCALAPPDATA%\FlowStudio`, extract the archive into the project root and
replace `main.py`. Run `python main.py` with the existing virtual environment.
No new packages or driver changes are necessary.

The original engine, gesture router, interception DLL bindings, filter session,
profile formats, macro library and button map are unchanged. The Device page is
replaced by the Hardware panel. Open **Device** in the existing sidebar.

## Receiver / battery telemetry
- Receiver presence and HID collections are refreshed by the existing 2-second
  scan. This indicates USB receiver detection, not wireless mouse power state.
- Click **Read status now** for a single request. The only transmitted report is
  `B5 01 00 00 00 00 00 00`, previously tested on this Amkette receiver. Matching
  eight-byte replies beginning `B5 01` are accepted. Unsolicited packets are ignored.
- The fourth byte (index 3) is shown as an **unverified reported percentage** only
  when it lies in 0–100. The prior capture was `B5 01 01 38 9C E0 40 00` (56).
  Related Acer firmware has been observed stuck at 56%. This is not a reliable
  battery gauge; no alerts or estimates of remaining runtime are produced.
- Enable periodic queries explicitly for each launch. Intervals: 15, 30, 60,
  120 seconds (default 60). New requests are paused during macro recording.
  HID I/O is separate from the capture engine. One request may be outstanding;
  read timeout is about 2 seconds after a successful write. Windows native
  open/write latency is not under that timeout. If closing during a query,
  periodic polling stops and closing is deferred until the request completes.
- Unplugging or changing the detected vendor path clears the history and invalidates
  old replies. Missing/ambiguous vendor collections block requests. Fast unplug/
  replug entirely between scans cannot be detected reliably.
- Up to 60 session samples are retained in memory, with timestamps and repeated
  candidate counts. A failed read does not silently turn the previous value into a
  fresh sample. **Copy session diagnostics** copies the raw data to the clipboard
  for manual sharing. No network requests or automated upload.

## Device settings
DPI and extra-button mode fields are manual notes, not actual detected settings.
Use the mouse's physical controls to change them. No firmware commands for DPI,
report rate, sleep timeout or onboard mappings have been verified. **Open Windows
mouse settings** opens the system settings page without altering anything;
Windows pointer preferences may affect other mice. **Save hardware preferences**
stores interval, DPI note and mode note in a separate `hardware_settings.json` in
`%LOCALAPPDATA%\FlowStudio`. Polling consent and sample history are not persisted.

## Test on Windows
1. With interception disabled, open Device and check VID/PID and all five HID
   collections. Click Read status now. Inspect RX; reported 56% is not evidence
   of actual charge.
2. Enable periodic polling at 15 seconds and observe two replies. Unplug receiver
   and check the panel clears; reconnect and repeat. Turn periodic polling off.
3. Save a known DPI note and mode note; relaunch and verify persistence. Polling
   should remain off after relaunch.
4. With polling enabled, run macros, automatic profiles and gestures in a scratch
   app. Confirm keyboard isolation, pointer motion and emergency stop. If polling
   causes errors or pointer latency, turn it off and report the diagnostics.
5. To investigate battery accuracy, compare candidate readings across a known
   charged state and normal use over time. Do not intentionally over-discharge
   a rechargeable battery. Export the session diagnostics manually.

## Validation
147 Python unittest tests passed (123 previous + 24 telemetry tests). Python
syntax and patch archive checked. Qt and actual Windows HID/driver hardware
execution were not available in the build environment. No claim of validated
battery accuracy or hardware settings writes is made.

Protocol reference (related firmware, not proof of Amkette field meanings):
https://github.com/ksanjeev284/acer-popgo-companion/blob/main/docs/HARDWARE.md
HID API: https://trezor.github.io/cython-hidapi/api.html
