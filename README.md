# FLOW Studio 0.2 — UI refresh (Windows prototype)

A graphite-and-lime UI with sidebar navigation, an interactive schematic, macro editor, profile management, HID collection table and activity log. The input engine is unchanged from 0.1. The diagram is illustrative, not a verified physical layout. Check the trigger selector and actual event behavior on your mouse.

## Upgrade existing installation
1. Quit the running FLOW Studio application (also stop AutoHotkey and X-Mouse Button Control to avoid conflicts).
2. Back up your old `main.py` and optionally `%LOCALAPPDATA%\FlowStudio\profiles.json`.
3. Replace only `main.py` with the one in this archive. Keep your existing `core` folder and virtual environment. No new dependencies are required for an existing working installation.
4. Run `python main.py` from the active virtual environment.

## Fresh installation
Extract into a new folder, not over your existing research files. From PowerShell:

    python -m venv .venv
    .\.venv\Scripts\python.exe -m pip install -r requirements.txt
    .\.venv\Scripts\python.exe main.py

## Usage
- Choose a profile and numbered marker or use the trigger selector. Edit a macro and save.
- Macro syntax: `key ctrl+c`, `wait 150`, `text Hello`, `key win+shift+s`, `key mute`. Blank preserves original event.
- Enable global remapping explicitly and select Start engine. Test in Notepad. Stop disables hooks; Ctrl+Alt+F12 pauses macros. Use Stop before restarting after emergency pause. Closing quits.
- Profiles are saved to `%LOCALAPPDATA%\FlowStudio\profiles.json`, same format and location as v0.1. Switching profiles stops the engine. Saving while active changes the mapping. Profiles are manually selected.
- The Device page shows HID collections; it does not issue proprietary configuration commands. Battery reporting and onboard remapping are not verified.

## Known limitations
Receiver detection is not device-specific interception. All remapped trigger events remain GLOBAL, affecting other keyboards and mice. The Win key itself is not suppressed, so Start menu behavior may occur. No firmware writes, automatic profiles, macro recording, installer or battery estimate. Side button order and horizontal wheel directions must be tested. Elevated apps may not accept injected events. The existing Windows hook engine has not been modified. The Python source compiles, but Qt GUI rendering and Windows hook behavior must be tested on Windows; PySide6 was unavailable in the authoring environment.


## v0.3 photo map update
Replace `main.py` and copy `assets/xs_flow.png` into the `assets` folder next to `main.py`. No dependency changes. The image is the supplied product photo, cropped only to remove transparent margins. Click a wheel or the extra button to select one of its triggers from a popup. The editor dropdown remains available. Side X1/X2 order and the thumb-rest extra-button location are provisional; DPI and mode switch are not mapped. The engine and profile file format are unchanged and global input remapping still requires consent.

## v0.4 numbered map
The map now uses five numbered callouts and matching selectable control cards. Wheel and extra-button groups open a trigger menu. Photo, lead lines and markers scale together. Hover and selected styles are retained. Replace main.py and assets/xs_flow.png. No engine/profile changes. The X1/X2 order and physical F11/Win+D location are still provisional.
