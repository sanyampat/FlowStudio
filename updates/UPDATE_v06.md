# FLOW Studio v0.6 — Macro Studio

## Install over working v0.5.2

1. Stop the engine and close FLOW Studio and AutoHotInterception Monitor.
2. Back up your existing project and `%LOCALAPPDATA%\FlowStudio\profiles.json`.
3. Extract `FlowStudio_v06_MacroStudio_Patch.zip` into your existing project directory (the directory containing `main.py`). Replace `main.py` when prompted. The patch adds `ui/macro_studio.py`, `core/macro_library.py`, `core/macro_recording.py`, and tests. It does not replace any existing core module, image, driver or requirements file.
4. Activate your working Python 3.12 virtual environment and run `python main.py`. No additional packages or driver installation are needed.

## Use the new page

Open **Macro Studio** in the sidebar. Name a macro; add Shortcut, Delay or Text actions. Double-click a row or select Edit to change it. Drag to reorder or use the arrow buttons. Remove deletes the selected action. The preview uses the existing `key`, `wait`, and `text` syntax. All actions are validated by the existing macro parser before assignment or library save. Up to 100 actions, waits 0–10000 ms per action.

**Save to library** stores the named sequence locally in `%LOCALAPPDATA%\FlowStudio\macro_library.json`. Search/load/delete saved macros in the left panel. Assigning a macro copies its current script to the selected button in the active profile. Editing or deleting the library entry does not change earlier assignments. Click **Save changes** on Button mapping to persist the assignment; then explicitly start the engine and complete its usual passthrough test. **Load current mapping** imports the currently selected button's script into the studio draft.

## Record keyboard shortcuts

Start with an empty draft or append to an existing draft. Release held keys, click Record shortcuts, and accept the prompt. For up to 30 seconds the non-suppressing keyboard listener converts supported Windows virtual keys into shortcut presses and delays, including keys pressed in other applications. The device interception engine is stopped for the entire recording and is not automatically restarted. F12 (reserved for stop during recording), the Stop recording button, the main Stop button, leaving the Studio page, or closing the app ends recording. A 100-action total limit also stops recording. Keys still perform their normal Windows/application actions, including F12. Do not enter passwords or other confidential text. Record only in a safe scratch application. Captured actions stay in memory until you explicitly save a library entry or save the assigned profile. Do not use the recorder as an exact text/IME recorder: unsupported punctuation/layout keys are skipped and counted; holds, autorepeat, simultaneous non-modifier keys and mouse clicks/movement are not faithfully recorded. Add literal text manually with the Text action. No mouse-motion/click playback is introduced because the tested v0.5.2 engine understands only key/wait/text.

## Smoke test on Windows

- Confirm the original button map and saved profiles still appear.
- Make a new macro `Hello test`: Text `FLOW_TEST`, Delay `200`, Shortcut `enter`. Reorder and edit an action, verify preview, save to library, close and reopen, and load it.
- Assign to F11 mode in the Isolation Test profile, save changes, start the engine and complete the existing passthrough check. In Notepad, verify the mouse triggers the text while the physical keyboard F11 remains unchanged. Stop and verify normal behavior.
- With engine stopped, record Ctrl+A, then Ctrl+C in a scratch Notepad window, press F12, return to Macro Studio. Check that shortcut and timing rows appear, then edit them. Recording does not automatically save or execute anything. Test the main Stop button and time limit as well.
- Check emergency stop and normal input restoration again before daily use.

## Testing and rollback

`python -m unittest discover -s tests -v` runs the automated suite. The build passed 31 existing routing/filter tests plus 26 new pure-Python library/recorder tests. The library tests use a small stand-in parser; the GUI uses the real existing parser. Python compile checks passed and existing core module hashes are unchanged. Qt rendering, actual Windows listener behavior, and end-to-end playback of recorded actions must be verified on your machine; no Windows runtime was available at build time.

If needed, close the app, restore `main.py` from your working v0.5.2 backup, and leave or remove the added Macro Studio modules. The old program ignores the separate macro library. Existing profiles remain in the original format. No driver reinstall is required.
