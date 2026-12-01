# FLOW Studio v0.9.7 — Performance & Diagnostics

Windows desktop application for the Amkette XS Flow 2.4 GHz receiver (32C2:0066).

This cumulative source release is based on the v0.9.4.1 UI hotfix. It includes the existing eight workspaces and mouse image. Back up the existing application folder, completely quit FLOW Studio (including the tray), and extract the archive into the same folder, replacing matching files. Keep your `.venv`, existing `driver/` directory and local settings. No driver DLL or installer is included; do not reinstall the working driver for this update. Use the existing Windows environment and run `python main.py`. See UPDATE_v095.md for the new actions, tests and limitations.

The app stores settings, profiles, library and gesture rules under `%LOCALAPPDATA%\FlowStudio`. The archive includes no user data. No firmware writes or new runtime dependencies are introduced.

Automated tests: `python -m unittest discover -s tests -v`. These use simulated controllers/driver; they are not proof of real hardware behavior. Optional local Qt smoke check: `python -m tools.ui_smoke` (no device I/O). Use a blank scratch document to test new playback and keep Ctrl+Alt+F12 available to stop the engine. If a Windows-specific issue occurs, return to your backed-up v0.9.4.1 source and settings; older versions cannot parse the new advanced commands.

## v0.9.7

See [UPDATE_v097.md](UPDATE_v097.md) for diagnostics, opt-in reconnection, crash-safe startup and Windows validation.

## v0.9.6
See [UPDATE_v096.md](UPDATE_v096.md) for the new opt-in radial quick-action workspace.
