# FLOW Studio v0.9.7.1 — engine status badge hotfix

Requires v0.9.7. Quit the application from its tray menu, back up main.py, and extract this ZIP into your existing project folder, replacing the matching files. Run `python main.py` as usual.

The non-interactive header status badge now draws two rounded pause bars in the paused state, a lime dot when active, and three amber dots while starting. It uses a fixed height matching the Start engine button's size hint, plain text for accessibility and the tray tooltip, and a consistent minimum width. The sidebar version is updated to 0.9.7.1; diagnostic exports retain the underlying 0.9.7 engine version. No engine, driver, profile, settings or asset changes.

Validation: 265 existing unit tests passed; Python syntax checks passed. Actual Qt rendering is not verified in the build environment (PySide6 unavailable). Run `python -m tools.ui_smoke` locally for the updated smoke test, and visually check the paused, starting and active states. The smoke test does not activate interception.
