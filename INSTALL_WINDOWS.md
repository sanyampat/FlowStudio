# FLOW Studio 1.0.2 — Windows x64 build and installation

**Public distribution candidate, not cleared for publication.** This kit extends the public v1.0 source and Windows hotfix with automatic external dependency setup and a first-run wizard. Public binary clearance is pending; see [THIRD_PARTY.md](THIRD_PARTY.md). It is not a precompiled EXE or signed installer. Building requires Windows x64, Python 3.12 x64, internet for build dependencies, and Inno Setup 6.3+ (or compatible 7.x). The finished application does not need Python, a terminal or Inno Setup to run. Python-script macros are the exception: they need an explicitly configured external Python interpreter.

## Build on your PC

1. In the running older FLOW Studio, save any changes. In Settings, turn off **Launch with Windows** and **Automatically activate macros at launch**, save, and Quit from the tray. Back up your project and the entire `%LOCALAPPDATA%\FlowStudio` folder. Do not delete the driver or virtual environment.
2. Extract this ZIP into a **new** directory such as `Desktop\FlowStudio_1.0.2`. Keep your old project as a rollback. No driver DLL is required to build; the application downloads and verifies the official DLL after installation, with a manual fallback.
3. Install Inno Setup from https://jrsoftware.org/isdl.php (6.3 or newer). If using winget, the official Inno Setup 6 package ID is `JRSoftware.InnoSetup`. Review applicable license terms. The builder can also accept `-Iscc 'C:\...\ISCC.exe'`.
4. From a normal PowerShell in the extracted project, run:

```powershell
.\Build-Windows.ps1
```

The old `-DriverDll` option has been removed. If downloaded script blocking prevents execution, inspect the script, then unblock only `Build-Windows.ps1` via `Unblock-File -LiteralPath .\Build-Windows.ps1`. Follow your machine's policies; do not turn off security features. For a nonstandard Python installation use `-PythonExe 'C:\...\python.exe'` (x64). `-AppOnly` builds the standalone directory without requiring Inno Setup.

The script creates a separate `.public-build-venv`, installs Python dependencies, runs regression tests, builds using PyInstaller in one-folder mode, checks required assets and the x64 PE files, rejects bundled driver assets, collects the dependency inventory and notices, then invokes Inno Setup. It writes:

- `dist\FlowStudio\FlowStudio.exe` — standalone app; keep the entire `FlowStudio` folder together, including `_internal`.
- `release\candidate-<id>\FLOW_Studio_1.0.2_Setup_x64.exe` — the install wizard (if not using AppOnly).
- `release\candidate-<id>\SHA256SUMS.txt` — checksum of the locally generated installer.
- `release\candidate-<id>\build-dependencies.txt` — exact dependency versions used by the build.

Each build writes `compliance-review/dependency-inventory.json`, collected wheel notices and `PUBLIC_RELEASE_REVIEW.md` beside the candidate. The payload manifest excludes the review directory added afterward. It is not a final installer file manifest or license clearance. Use `-OutputDir` if Inno file locking recurs; an existing output directory gets a fresh candidate subdirectory. The separate `.public-build-venv` uses pinned direct dependencies (Qt Essentials only); exact transitive versions are recorded. Review and freeze those versions before a public build.

The installer itself is unsigned, not validated on Windows by the authoring environment, and is intended for personal testing. A checksum checks file integrity, not publisher identity. If Windows blocks the installer, investigate the reason; do not disable security protections.

## Install and use

First try `dist\FlowStudio\FlowStudio.exe` with the receiver connected and all other FLOW versions completely quit. The first frozen launch of this version opens the setup wizard (unless at sign-in) and skips automatic engine startup. Complete the check and manually start the engine. Check the UI, receiver and saved profiles, then start the engine deliberately. Fully quit again before running the installer. The setup uses a per-user install in `%LOCALAPPDATA%\Programs\FLOW Studio` by default, adds a Start menu shortcut, offers an optional desktop shortcut, and registers an uninstaller in Windows Settings. The named mutex guards against upgrading/uninstalling while this app is running. Older source versions have no installer mutex, so manually close them as well. Do not force-terminate the engine.

The existing settings and profiles are not copied or reset. Installed and source versions use the same data folder. Never run both together. Re-enable launch at sign-in only from the installed app's Settings page; it writes the installed EXE path, replacing the old startup entry. Re-enable automatic engine startup if desired after testing.

## Driver workflow

Neither the API DLL nor the kernel driver is bundled. The installer offers to launch FLOW Studio and set up required components. In the first-launch dialog choose **Set up required components**, consent to downloading the exact official archive if the library is missing, and wait for the read-only check. A working existing driver is reused. If and only if no driver is detected, an explicit second approval and Windows UAC launch the verified official command-line installer. Restart Windows manually, reopen FLOW and verify the receiver. No macros start automatically. Use Settings > Open driver setup or the manual/offline fallback if necessary. Do not reinstall a working driver or bypass security protections. See [SETUP_DRIVER.md](SETUP_DRIVER.md) for the hashes, risks and troubleshooting. Uninstalling FLOW leaves the driver, external DLL and user data alone. Windows x64 only; no ARM64 or 32-bit support.

## Advanced macro scripts

Existing key, mouse, delay, repeat, URL, application and PowerShell actions retain their syntax. For `script C:\...\file.py` in the packaged app, explicitly choose a trusted installed interpreter:

```powershell
[Environment]::SetEnvironmentVariable('FLOW_PYTHON_EXE', "$env:USERPROFILE\Desktop\FlowStudio\.venv\Scripts\python.exe", 'User')
```

Adjust the path to your actual Python executable. Fully quit and relaunch FLOW Studio from a session that sees the updated environment (sign out/in if necessary). This can point to an external virtual environment that contains the dependencies for your scripts. Python is not needed for other macros. The app never treats its own frozen EXE as Python, installs Python automatically, elevates script execution, or bypasses PowerShell execution policy. The existing session-only launching permission remains required.

## Windows release checklist

- [ ] Source tests succeed and the builder generates both the EXE and setup.
- [ ] With the old app quit, standalone EXE opens, shows all ten workspaces and the correct paused badge and schematic.
- [ ] Installer creates shortcuts and Windows Settings uninstall entry; app opens via Start menu without a terminal.
- [ ] Profiles, library, app rules, gestures, radial menus, DPI and diagnostics remain intact.
- [ ] Fresh installation without a DLL opens setup and cannot start macros. Test download consent/decline, hash mismatch/network failure, automatic DLL import, and manual fallback.
- [ ] Existing working driver is reused without elevation. On a disposable clean Windows system with physical receiver and recovery access, test missing-driver installation, UAC decline, failed/partial install, restart gate and post-restart check.
- [ ] Receiver is identified correctly. First launch does not activate macros automatically.
- [ ] Test mouse-only F11/Win+D and physical keyboard isolation, gestures and radial release/cancellation.
- [ ] Stop / Ctrl+Alt+F12 works, including when minimized. Reconnect only if enabled; emergency stop disarms it.
- [ ] Test a small local Python script (if needed) and a benign launch action with permission enabled.
- [ ] Check tray exit, startup registry path, sign-in behavior and single-instance guard.
- [ ] Attempt reinstall while app is running: installer should request closing it, not kill it.
- [ ] Uninstall after Quit; application files/shortcuts and matching installed startup entry are removed. Local data, user-imported DLL and kernel driver remain.
- [ ] Reinstall and verify previous configurations are still available.

## Rollback

Quit the installed app. Uninstall it from Settings > Apps > Installed apps. This intentionally leaves `%LOCALAPPDATA%\FlowStudio` and the kernel driver untouched. Open your backed-up source version and restore backed-up data only if needed, after quitting all versions. Reconfigure source startup if desired. Uninstall the kernel driver separately only if you explicitly want to remove it and follow its upstream procedure. Keep the full old project until the release candidate is validated.
