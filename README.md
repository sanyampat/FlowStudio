# FLOW Studio 0.1 (Windows prototype)
Extract into a new folder, not over your existing research files. Quit AutoHotkey and X-Mouse Button Control before testing. In PowerShell:

    python -m venv .venv
    .\.venv\Scripts\python.exe -m pip install -r requirements.txt
    .\.venv\Scripts\python.exe main.py

Select Productivity or create a profile. Select a trigger, enter actions, Save. Check global remapping consent, then Start. Test in Notepad. Stop disables hooks; Ctrl+Alt+F12 pauses macros. Closing quits. Profiles are saved under %LOCALAPPDATA%\FlowStudio. No firmware writes.

Macro syntax: `key ctrl+c`, `wait 150`, `text Hello`, `key win+shift+s`, `key mute`. Blank mapping preserves original event. Profiles are manually selected. Side button ordering must be tested. F11 and Win+D are GLOBAL; keyboard events from other devices are also remapped. Win key itself is not suppressed, so Start menu behavior may occur. Receiver detection is not device-specific interception. No battery estimate because 56% is unverified. No raw input attribution, onboard programming, recording, automatic profile switching, or installer yet. Windows hook behavior requires real Windows testing. Elevated apps may not accept injected events. Use Stop before restarting after emergency pause.
