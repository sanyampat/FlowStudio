# FLOW Studio v0.9.4 — Settings & background operation

## Update
1. Quit FLOW Studio completely (not just minimize it). Back up your working v0.9.3 source folder.
2. Extract this patch into that same folder. Keep `core/`, `assets/`, driver files, `.venv`, and your existing user data.
3. Run `python main.py` from your virtual environment. No new packages or driver reinstall.
4. Open **Settings** in the sidebar and explicitly save your preferred options.

## Features
- Windows sign-in launch using the current user's `HKCU\Software\Microsoft\Windows\CurrentVersion\Run` entry, named `FLOW Studio`. No elevation requested. Windows can still disable startup entries through Settings / Task Manager. Uses the current Python environment and an absolute source path; save settings again if you move the project or change environments. If uninstalling, disable startup first.
- Start hidden in the tray on Windows sign-in; manual launch opens normally. Close-to-tray is a separate opt-in; tray **Quit FLOW Studio** exits after existing save prompts and driver/telemetry cleanup. If no tray is available, the window stays accessible.
- Tray open/start/pause/quit actions, live engine tooltip; optional Windows global pause shortcut Ctrl+Alt+F10 (registration can fail if taken by another application). Ctrl+Alt+F12 is unchanged.
- Optional automatic macro activation on future launches. Defaults OFF. Requires confirmation when enabled and a valid saved startup profile, receiver and existing driver/filter checks. No automatic restart after failure, receiver disconnect, pause, emergency stop or profile changes. Manual verification can still be requested; when required at automatic launch the window remains visible.
- Restore smart profiles, advanced gestures, live passive DPI monitoring and manual verification from explicit application preferences. These are startup defaults, not a record of every toggle. Battery polling remains session-only. Changing preferences does not modify running engine mappings; session defaults apply on the next launch. Close-to-tray, backups and pause shortcut take effect on save.
- JSON profile export/merge import; validates supported controls and macro syntax before writing. Imported same-name profiles replace existing mappings only after confirmation. Existing named profiles are not deleted, preserving linked rules. Export includes current editor contents. Import stops the engine and backs up the existing saved profile file. Unsaved edits outside replaced profiles are saved with the import. Review imported macros before activating them.
- Automatic previous-version profile backups on changed saves (default ON); ten latest retained. Restore by importing a backup. These backups contain button mapping profiles only, not macro library, application rules, gesture or hardware preferences. The other configuration files are preserved unchanged.
- Per-user single-instance lock prevents duplicate launches from this version, including Windows startup. It does not detect earlier FLOW Studio versions that do not implement the lock.

## Data
`%LOCALAPPDATA%\FlowStudio\application_settings.json` stores app preferences. Existing files stay where they are. `backups\profiles_*.json` contains previous saved mappings. The source update contains no executable or driver binary.

## Test on Windows
1. Open Settings. Verify automatic engine activation is OFF and no new startup entry was registered automatically.
2. Save a startup profile and session preferences, quit, relaunch and verify restoration. The engine should remain off unless you explicitly enable automatic activation.
3. Enable close-to-tray; close, reopen via tray, pause and manually resume. Test Ctrl+Alt+F10 if enabled, and verify Ctrl+Alt+F12 still works.
4. Export profiles, change one mapping, save, open backups and import the previous saved version. Confirm original rules and library are intact. Check malformed import is rejected.
5. Enable Windows sign-in launch with start-in-tray; sign out and back in (save other work first). Check for only one instance. Disable startup again if not desired.
6. If desired, enable automatic engine activation only after confirming your mappings and receiver; test next launch, and confirm stopping does not trigger restart.
7. Optional `python -m tools.ui_smoke` uses temporary profiles and mocked registry/receiver. No driver activation or HID writes. Regression suite: `python -m unittest discover -s tests -v`.

## Verification and limitations
173 automated unit/regression tests passed in the build environment, including 16 application settings tests; Python syntax and archive checks passed. All files under `core/` remain byte-for-byte unchanged from v0.9.3. PySide6 was unavailable here, so Qt smoke, real registry/hotkey registration, Windows sign-in and physical receiver behavior require local validation. Startup is not a Windows service and only runs in the signed-in user's session.

## Rollback
Turn off **Launch FLOW Studio when I sign in** and save, then Quit from the tray before restoring v0.9.3 source. If needed, remove the FLOW Studio startup entry in PowerShell: `Remove-ItemProperty -Path 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Run' -Name 'FLOW Studio' -ErrorAction SilentlyContinue`. Existing profile files remain compatible. v0.9.3 ignores the new settings file.
