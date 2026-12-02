# FLOW Studio 1.0.1 — Interception driver setup

FLOW Studio uses the official Interception API instead of global pynput listeners. It does not bundle, install or modify a driver or write proprietary mouse HID reports. It still uses pynput to emit assigned macros. No global-remapping fallback exists.

## Before installing
Interception v1.0.1 is a legacy kernel input filter officially tested through Windows 10. Windows 11 installation and compatibility problems have been reported. A kernel filter can disrupt input or conflict with other software even before FLOW starts; keep a separate keyboard/mouse available, back up your work and create a restore point if possible. Do not disable Secure Boot, Memory Integrity, driver-signature checks or security protections to use it. If Windows blocks it, stop and use a different backend. Do not use this on a machine where installation is prohibited.

1. Quit FLOW Studio, X-Mouse Button Control, AutoHotkey and other remappers. Back up the current project and `%LOCALAPPDATA%\FlowStudio\profiles.json`.
2. Download the official binary release from https://github.com/oblitum/Interception/releases/latest . Extract the official release ZIP; do not use unofficial modified DLLs or drivers.
3. Open an Administrator PowerShell in the release's `command line installer` folder. Run `./install-interception.exe` without arguments to read its instructions, then, if the machine is compatible and you accept the risk, `./install-interception.exe /install`. Reboot. Do not install repeatedly if the first attempt fails.
4. Open FLOW Studio. The first-launch setup wizard opens on a fresh launch, or use Settings > Open driver setup. Select `library/x64/interception.dll` from the official v1.0.1 ZIP. The app checks the exact SHA-256 `ab88164c11b1b48488772d4c3bfaa4509d5b0ae9dbc5a691dc4f96f0260443c8` before copying it atomically to `%LOCALAPPDATA%\FlowStudio\driver\x64\interception.dll`. You may select your existing working official DLL instead. Do not bypass the hash check or load modified libraries. The legacy project/installer DLL is not automatically loaded or migrated.
5. Click **Check driver and receiver**. The subprocess opens the driver and checks exactly one matching keyboard and mouse collection/slot, without enabling filters. If it fails, times out or crashes, close the wizard and troubleshoot; the macro engine remains blocked until a successful check. A successful check does not prove input isolation. For source diagnostics after import, run `python -m core.interception` while the engine is stopped.
6. Close the setup wizard. Create a test profile. Assign `text FLOW_TEST` to one trigger at a time. Save, tick the device-specific consent checkbox and click Start engine. Wait for the Activity log to report that filters are ready. In Notepad, test the mouse and the real keyboard separately. Use Stop before switching mappings, disconnecting the dongle or plugging in other input devices.

## Expected tests
* Mouse F11 -> macro; real keyboard F11 -> normal F11 behavior, not macro.
* Mouse Win+D -> macro; real keyboard Win+D -> show desktop as normal.
* Target side button -> macro; another mouse's corresponding button -> original action.
* Unmapped buttons and ordinary movement -> original action.
* Stop or Ctrl+Alt+F12 -> stop the macro worker and release filters. If stopping fails or inputs misbehave, stop testing, close FLOW if possible and reboot; uninstall the driver if needed.
* Save while active stops the engine. Click Start again after editing.

## Rollback
Quit FLOW. In an Administrator PowerShell in the official installer directory run `./install-interception.exe /uninstall` and reboot. Restore your backed-up working version if desired. The profile JSON format is unchanged. If Windows input is disrupted, use Windows recovery or the restore point as appropriate; do not repeatedly reinstall the driver. See the upstream documentation.

## Limits
Device identification uses hardware IDs, not unique physical serial numbers; exactly one matching receiver keyboard and mouse is required. Identical receivers cannot be distinguished, and hotplug behavior of the legacy driver is unverified. The backend rechecks identity on captured events and periodically, stops on errors/disconnect, and attempts filter cleanup; neither kernel-driver stability nor guaranteed crash recovery can be established without Windows testing. The Win+D policy buffers the target Win down for up to 250 ms to distinguish a chord, so delayed or missing key releases can affect behavior. Wheel direction and X1/X2 positions require testing. Injected keyboard shortcuts may interact with concurrently pressed physical keys, and elevated applications may reject injection. The original personal v1.0 installer was validated on one Windows 11 x64 PC; this is not a certified driver or a guarantee of broader compatibility. Check upstream licensing before redistribution/commercial use.

## Tests
`python -m unittest discover -s tests -v` tests pure event routing, including F11, Win+D, timeout, queue-full passthrough, mouse packet preservation, hardware-ID matching and struct sizes. These tests do not load a driver or prove physical isolation. `python -m compileall -q main.py core tests` checks syntax.

The user-supplied DLL and setup marker remain in user data on uninstall. To recheck the driver, open Settings > Driver setup while the engine is stopped. The private DirectIO compatibility path still requires the exact tested DLL; its upstream licensing/permission status remains a public-release gate.
