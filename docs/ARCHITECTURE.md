# Architecture

`main.py` constructs ten PySide6 workspaces and coordinates profile persistence, foreground detection, hardware telemetry and engine lifecycle. `ui/` contains the specialized workspaces. `core/device.py` finds receiver collections; `core/interception.py` binds the upstream API with ctypes; `core/filter_session.py` verifies and cleans up filters. `core/input_policy.py` routes receiver key/mouse reports. `core/engine.py` handles capture and the base macro DSL. Smart profiles, gestures, advanced playback, radial routing and diagnostics extend the engine in separate modules. The capture path forwards unmapped input. There is no global remapping fallback.

The macro queue is bounded; playback checks cancellation and attempts to release owned keys/buttons. External launches require session permission. Recording is intentionally separate from interception and opt-in. `core/telemetry.py` and `core/dpi_monitor.py` handle optional HID observations; the watchdog requests shutdown, not forcible thread termination. `app_settings.py` handles local settings and ordered profile backups. `release_info.py` coordinates installer interlock and first frozen launch.

## Testing

`python -m unittest discover -s tests -q` exercises simulated routing, parsing, cancellation, persistence and recovery; `python -m tools.ui_smoke` is an optional desktop check using temporary profiles and mocked device scan, not a driver test. Run physical tests manually using a harmless scratch app. CI never installs drivers or publishes release artifacts.
