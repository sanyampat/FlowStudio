# FLOW Studio v0.9.3 — Premium UI

Extract into the existing **v0.9.2** project directory with FLOW Studio closed. Keep a backup of the previous project. No dependencies or driver updates are required. Run `python main.py` using the existing virtual environment.

## What changed
- Custom branded title bar: drag, double-click to maximize/restore, minimize, close; eight resize grips using Qt native move/resize when supported, manual fallback otherwise. Existing close/unsaved-change behavior remains.
- Compact persistent header and engine safety strip; all 7 original pages retained. Modern toggle styling uses local SVG assets. Native checkbox state, focus and keyboard interaction are preserved.
- Button map and Macro Studio panels reflow into a vertical stack on narrower windows. Device Live page reflows too; Device now has Live device, Battery diagnostics and Preferences tabs with independent scrolling. Smaller pages may still require scrolling. No controls are removed.
- Subtle 145 ms page fade and 260 ms hotspot selection pulse; toast feedback for saves, engine activation/stopping, recording stop, assignment and copying hardware diagnostics. Dialogs for errors/confirmations are retained. Activity has a Copy log button.
- Smart profile and gesture editors have distinct cards for editing and settings. The original mouse photograph and hotspot coordinates remain.

## Fallbacks
In PowerShell, before launching:
```
$env:FLOW_NATIVE_TITLEBAR = '1'
$env:FLOW_REDUCED_MOTION = '1'
python main.py
```
The first restores the standard OS title bar (use if snapping, resizing, or taskbar behavior is problematic); the second disables page and hotspot animations and toast fades. Remove either variable to restore defaults (`Remove-Item Env:FLOW_NATIVE_TITLEBAR` or `Remove-Item Env:FLOW_REDUCED_MOTION`). These are per-terminal options, not persisted settings.

## Preservation and verification
`core/` is byte-for-byte unchanged. Existing profile JSON, library, gesture and hardware settings formats are unchanged. No new automatic interception or telemetry opt-in, no new hardware commands. Battery research remains deferred and the existing USB candidate is still explicitly unverified. Fast start and optional manual passthrough remain available. Emergency stop: Ctrl+Alt+F12.

157 existing unit tests passed in the build environment; all Python files compiled. PySide6 is unavailable in the build environment, so GUI rendering, animations, native window behavior, and Windows device regression have NOT been tested here. For a local UI-only smoke test with temporary settings and a mocked receiver scan (no interception or HID queries): `python -m tools.ui_smoke`. It uses your installed PySide6 and pynput. Test at normal and maximized window sizes; check save toasts, profile navigation, Device tabs, macro builder and gestures. Finally start the real engine and check the emergency stop.
