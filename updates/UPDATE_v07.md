# FLOW Studio v0.7 — Smart profiles

## Update from working v0.6

Stop the engine and exit FLOW Studio (and AHI/X-Mouse if running). Back up your project and `%LOCALAPPDATA%\FlowStudio`. Extract the patch into the existing project, overwriting the specified files. Keep the existing v0.5.2 driver DLL, image assets, virtual environment and core backend. Run `python main.py` as before. No new dependencies or driver installation.

## Set up application profiles

1. In Button mapping, create and save named profiles, for example `VS Code` and `Opera`. In a scratch test, map F11 mode to `text CODE_TEST` in the first and `text OPERA_TEST` in the second. Blank controls pass through (they do not inherit individual mappings from the fallback).
2. Open App profiles. Enter `Code.exe` (or Browse to the executable) and select VS Code; choose Add / update rule. Repeat with `opera.exe` and Opera. Use last app can identify the executable if you switch to the application for a moment and return.
3. Choose a fallback for other identified executables, or Original input (no macros). Save rules. The rules are local in `%LOCALAPPDATA%\FlowStudio\app_profiles.json`, separate from the existing profile and macro library files.
4. Check Enable automatic application profiles, enable device-specific interception, then Start engine. If prompted, perform the normal live passthrough calibration on each interface with at least one mapped control across the linked and fallback profiles. The calibration press is forwarded normally.
5. Switch between the apps without restarting. Press the mapped button in a safe scratch document in each. Confirm the live profile label changes and normal keyboard F11 still works.
6. Test an unmapped control in each app, an unlinked app, and emergency stop (`Ctrl+Alt+F12`). Test a macro with a delay, then switch windows during that delay. Remaining actions should be cancelled if focus change is detected.
7. For manual mode, uncheck automatic profiles, choose your normal profile, and Start again. Automatic mode is opt-in each launch; rule links persist. Editing or saving profiles/rules may stop the engine intentionally. Start again after changes. The editor profile is independent of the live automatic profile.

## Technical behavior and limits

- Matches executable basenames case-insensitively, not window titles or web tabs. Programs with identical executable filenames share a rule. Packaged/hosted applications may report a host executable.
- Unknown or inaccessible process identity and FLOW Studio's own windows use original input in auto mode. Manual mode behaves as in v0.6.
- The existing capture loop, filter session, input router and driver binding are unchanged. A subclass selects a saved mapping at dispatch time; the filter set is the union of mapped triggers. There is no filter reconfiguration on application switches. Win+D may incur the existing chord detection delay even in an unmapped profile.
- Foreground HWND/PID is checked before queued playback, before each step/key/character and during waits. Remaining actions are cancelled on observed focus changes. This is best-effort, not atomic with Windows input injection; rapid switches or elevated/secure windows may behave differently. A macro intended to switch windows and continue typing in the new window is not supported in automatic mode. The original triggering input may already have been consumed when playback is cancelled.
- No window titles, foreground history or keystrokes are recorded by the app-profile monitor. Last seen external executable is session-only; rule filenames/profile links are saved locally.
- Existing interception driver setup, emergency stop, receiver identity checks and passthrough calibration still apply. No global input fallback, firmware changes or driver installation.
- 83 automated tests passed on the build host (57 previous tests + 26 new policy/persistence/playback tests); syntax checked. Windows foreground API calls, UI rendering, and actual hardware behavior for this update require testing on your PC. The new tests use simulated input rather than live Windows hooks.
