# FLOW Studio 1.0.2 — Interception driver setup

FLOW Studio uses an external Interception driver and API library for device-specific remapping. No driver archive, installer, DLL or kernel filter is bundled. Automatic setup downloads the pinned upstream release with consent; only the official command-line installer is elevated. The macro application remains a normal per-user process. No proprietary HID writes or global-remapping fallback are added.

## Before installing
Interception v1.0.1 is a legacy kernel input filter officially tested through Windows 10. Windows 11 installation and compatibility problems have been reported. The filter can affect all input devices and conflict with games or security software. Save work, have a recovery plan and spare input devices, and create a restore point if possible. Do not disable Secure Boot, Memory Integrity, driver-signature checks, antivirus or organizational security policy. If blocked, stop. Quit other remappers and back up `%LOCALAPPDATA%\FlowStudio`. Do not reinstall a working driver.

## Recommended: automatic setup
1. Connect exactly one supported XS Flow 2.4 GHz receiver. Run FLOW Studio and click **Set up required components** in the first-launch dialog (or Settings > Open driver setup). If the verified library already exists, no download is needed.
2. If the library is missing, approve the download from the official GitHub release. FLOW verifies the archive and exact DLL/installer bytes and imports only the DLL into `%LOCALAPPDATA%\FlowStudio\driver\x64\interception.dll`. This does not install a kernel driver.
3. The isolated read-only check opens the driver context and checks the keyboard/mouse slots without applying filters. If it passes, skip driver installation and finish setup. If the receiver is missing, connect it and try again.
4. Only after the check fails and no existing driver registration, class filter or driver file is found, **Install missing driver (administrator approval)** becomes available. Review the risk prompt, approve the download/installation, and approve Windows UAC if you intend to continue. The visible official `install-interception.exe /install` runs with administrator privileges. FLOW never changes security settings or silently elevates itself. Partial, existing or unknown driver state is not automatically repaired.
5. Read the official installer's output. Exit code alone is not proof of success. Save work, then choose Windows Start > Power > **Restart** (not Shut down). FLOW records a pending-restart marker before launching the installer and will not activate macros before a changed Windows boot timestamp and successful receiver check. It does not restart Windows automatically.
6. Reopen FLOW, click **Set up required components** (or **Check driver and receiver**). If the check succeeds, close the wizard. Create a harmless Notepad macro, save, give device-specific consent and manually start the engine. Test emergency stop before enabling startup.

## Manual / offline fallback
Download [the exact upstream release](https://github.com/oblitum/Interception/releases/tag/v1.0.1), extract it, and verify the hashes below (PowerShell `Get-FileHash -Algorithm SHA256 <path>`). If missing and compatible, read the official installer instructions by running it without arguments in an administrator terminal; follow the official `/install` procedure and restart Windows. Do not repeatedly install on a failed or partial installation. In the FLOW setup dialog, select `library/x64/interception.dll` (or the exact previously working copy), then **Check driver and receiver**. The wizard does not automatically load the old project DLL. If an automatic attempt is pending, a restart and successful read-only check are still required. If the reboot marker is unreadable or the Windows CIM boot query fails, leave macros disabled and seek support; do not manually bypass the marker. An interrupted or failed installation may require manual upstream recovery and a new reboot before checking again.

## Pinned download provenance
The automatic flow uses only HTTPS and the exact official release URL, allowing GitHub release-asset redirects. These are SHA-256 pins from the previously obtained reference archive, not a signature or upstream guarantee. If the release changes, the download is refused. Do not update pins just to bypass a mismatch.

| File | SHA-256 |
| --- | --- |
| `Interception.zip` (389119 bytes) | `ad038963d6413055765128b0b931f6e765147c9916dba79e65d872b261f9af10` |
| `library/x64/interception.dll` (11264 bytes) | `ab88164c11b1b48488772d4c3bfaa4509d5b0ae9dbc5a691dc4f96f0260443c8` |
| `command line installer/install-interception.exe` (470528 bytes) | `e137863a79da797f08e7a137280ff2a123809044a888fd75ce9c973198915abe` |

Official download: https://github.com/oblitum/Interception/releases/download/v1.0.1/Interception.zip . The release is pinned even if a later upstream release appears. The installed x64 DLL is hash-checked again when opened. A setup success is not proof of input isolation; test on your system. For source diagnostics after import, run `python -m core.interception` while the engine is stopped.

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

The external DLL and setup/reboot markers remain in user data on uninstall. To recheck the driver, open Settings > Driver setup while the engine is stopped. The private DirectIO compatibility path still requires the exact tested DLL; its upstream licensing/permission status remains a public-release gate.
