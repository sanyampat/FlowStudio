# FLOW Studio v0.9.1 — polish, fast start and research lab

Close FLOW Studio and AutoHotInterception Monitor, back up the v0.9 folder, and extract this patch into the existing project. Run `python main.py`. There are no additional application dependencies.

The UI keeps the original mouse map, controls, pages and saved data. It adds a framed status toolbar, active/paused status colors, more spacing, improved navigation and menu/focus styling, visible combo arrows, and correct DPI note options (400/800/1600/2400/3200). Existing nonstandard DPI notes remain available as legacy notes.

## Fast start

Explicit consent to device-specific interception and Start are still required each launch. Manual passthrough is now optional, unchecked by default in the UI. Fast start still checks the exact receiver, DLL identity, existing filters and SET success. Unexpected or changed devices stop interception. Emergency stop remains Ctrl+Alt+F12. Stop the engine before unplugging the dongle. A successful SET is not independent proof that events are being captured, particularly on this machine where filter readback is unavailable. If macros do not work, or after replacing the receiver/driver or updating Windows, enable Run manual passthrough test and start again. No security changes, no new driver, no global fallback. Release buttons and keys before starting. The underlying FilterSession, Interception binding, SmartEngine and GestureEngine are unchanged; the common capture loop is extended.

## Research experiments (outside application)

Stop and close FLOW Studio and other remappers/telemetry tools first. Keep the receiver connected in 2.4 GHz mode. In the project directory, run:

```
python -m research.hid_lab order
python -m research.hid_lab dpi
python -m research.hid_lab battery --label before_charge
```

The first experiment alternates 0x2D and 0x2E before status reads to test the response-buffer hypothesis. The DPI experiment captures six states (initial + five physical presses) and repeats the ten already tested commands twice in each state. It does not assume the starting DPI or cycle order. Keep the mouse awake. The battery experiment samples only 0x01 five times; charge normally and repeat with label after_charge, or after normal use with label later. No unknown commands, configuration writes or brute forcing. The exact semantics of earlier tested output reports remain provisional. Captures are saved under research/capture_*.json. Upload the captures for interpretation. A stable candidate is not proof of battery accuracy.

Optional BLE comparison: switch to a paired Bluetooth channel. Check the battery level in Windows Bluetooth settings first. In the virtual environment install the optional tool with `python -m pip install bleak`, then run:

```
python -m research.ble_battery --label before_charge
```

Explicitly select your mouse from the list. The script only reads the standard 180F / 2A19 battery service and lists service UUIDs; it does not write GATT characteristics. A connected mouse may not advertise during scanning; missing device or service is inconclusive. Repeat after charging. Bluetooth mode is for research; the existing macro engine targets only the USB receiver. Switch back to 2.4 GHz before running FLOW Studio.

No actual hardware DPI write command or accurate battery meter has been established. Do not use the Plus model's proprietary commands on this model. Windows GUI rendering and driver/hardware tests remain pending. 150 simulated tests (147 regression + 3 new fast-start tests) passed in the build environment.
