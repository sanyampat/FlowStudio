# FLOW Studio v0.5 — device-specific prototype

The v0.4 numbered map, image asset, GUI and profile format are retained. The previous global hook engine is replaced by an optional Interception backend. See SETUP_DRIVER.md before installing anything. Windows driver compatibility and real device isolation must be validated locally. No driver binary is bundled, and no firmware settings are written.

## Update
Close FLOW Studio and back up your project. Extract the patch into the existing v0.4 project root. Retain the existing assets, virtual environment and any research scripts. A complete source archive is also available. No additional Python dependencies are required if v0.4 already runs. Run the read-only `python -m core.interception` check after optional driver setup; do not enable the engine if it fails.

## Use
Run `python main.py`. Assign a macro (`key ctrl+c`, `wait 150`, `text Hello`) and Save. Tick device-specific interception and Start. Save or profile switching stops the engine; restart after editing. Stop or Ctrl+Alt+F12 requests filter cleanup. Profiles remain in `%LOCALAPPDATA%\FlowStudio\profiles.json`.

## Verification
Run `python -m unittest discover -s tests -v`. These are simulated routing tests only. See SETUP_DRIVER.md for Windows test and rollback procedures.
