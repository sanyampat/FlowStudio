# v0.9.5 — Advanced Macro Engine

## Update

Completely quit FLOW Studio via the tray. Back up both the project directory and `%LOCALAPPDATA%\FlowStudio`. Extract all files to your existing project root and replace matching files. Keep the existing Python virtual environment, driver files and settings. Run `python main.py`. This is a cumulative source archive based on v0.9.4.1, not an EXE or driver installer. The receiver capture loop is unchanged; parsing, gesture routing and the playback worker are extended.

## Macro action reference

One action per line. Existing `key`, `wait` and `text` remain supported. Actions can be inserted visually in Macro Studio. The 100-line sequence limit remains.

| Syntax | Meaning |
| --- | --- |
| `key ctrl+c` | Press/release a shortcut |
| `wait 150` | Delay 0–10000 ms |
| `text Hello` | Type text |
| `keydown ctrl` | Hold a key |
| `keyup ctrl` | Release a key owned by this sequence |
| `click left` | Click at current pointer location |
| `mousedown left` | Hold a mouse button |
| `mouseup left` | Release a button owned by this sequence |
| `move 500 300` | Set absolute desktop coordinates, including negative coordinates |
| `scroll 0 -2` | Horizontal, vertical wheel steps (positive right/up) |
| `repeat 3` | Repeat the whole following sequence 2–20 times; must be first |
| `launch https://example.com` | Open HTTP(S) URL in default browser |
| `launch C:\Windows\notepad.exe` | Open a local file/application with Windows |
| `script C:\Scripts\test.py` | Start local Python script with current Python |
| `script C:\Scripts\test.ps1` | Start local PowerShell script using existing execution policy |

Mouse button names: left, right, middle, x1, x2. Script and file paths can have spaces; do not add quotation marks or command-line arguments. Nested loops and arbitrary shell commands are not supported. Launching requires the explicit **Allow application / script launching this session** checkbox and a new engine start. It is disabled after relaunch. Use only files and macros you trust. Turning off the checkbox cancels current and queued macros; already opened processes are not terminated. Automatic profiles may cancel any remaining steps when a launch changes foreground window. Put launches at the end of sequences.

## Recording

Open Macro Studio. Choose **Shortcuts** (original behavior) or **Keys + mouse** (individual key holds, mouse button presses/releases, wheel steps and pointer positions at clicks/scroll). Explicitly confirm recording. The engine stops before capture, keys/mouse still act normally, and recording is capped at 30 seconds and available action slots. F12 stops capture. Do not type secrets; recording captures supported inputs across applications, not just this mouse. Nothing is written until Save. Use F12 rather than the Stop button to avoid recording the stop click. The raw movement path is not recorded; drags preserve endpoints, not intermediate trajectory. Some keys, IME and keyboard-layout-specific punctuation are unsupported. Coordinates depend on desktop resolution, scaling and monitor arrangement; review before playback.

## Hold to repeat

In Gestures, choose a profile, **Hold to repeat**, and Side X1, Side X2 or Middle click. Enter a macro such as `text .` and save. Enable gestures, then start engine. A short tap still invokes the ordinary assigned macro (or passes through if none). Holding past the existing hold threshold repeats the sequence while pressed with a 100 ms gap between runs. Release, focus change, cancellation or 30-second hold deadline stops the job. It is exclusive with other advanced gestures on the same button (including combos); launch/script actions are prohibited in hold-to-repeat. Only one playback worker exists, so other macros may queue while it runs. Cancel clears the queue. If a repeat job is queued behind a running job and released before execution, it is skipped.

## Cancellation

Use Activity → Cancel macros or tray → Cancel running macros to stop current/queued playback without turning off mapping. Ctrl+Alt+F10 pauses the engine if the existing optional shortcut is enabled; Ctrl+Alt+F12 is emergency stop. Playback attempts release of every key/button it injected and still owns on exit, including on exceptions, cancellation and foreground changes. Cleanup cannot undo actions already performed, terminate launched processes, or guarantee recovery from an OS-level injection failure. Use ordinary input to release a stuck key if necessary and stop the engine.

## Local tests

1. Start engine with an old profile; check existing shortcut, horizontal wheel, extra-button mode, physical keyboard isolation and normal pointer movement.
2. Assign `repeat 3` / `text HELLO` / `wait 150` to Side X1; expect HELLO three times in Notepad.
3. Assign `keydown shift` / `wait 2000` / `keyup shift`; cancel or emergency stop during the delay and verify subsequent typing is unmodified.
4. Record a small keyboard/click/scroll sequence in a scratch app. F12 to stop, inspect action sequence, save to library, assign, replay in the same desktop layout. Verify the pointer/click target before running.
5. Create a separate profile with hold-to-repeat `text .`; hold for a second then release. Test short tap, release during delay and focus switch. Verify a subsequent ordinary macro still works.
6. Test `launch C:\Windows\notepad.exe` with permission OFF (blocked; Activity explains), then explicitly enable permission and restart. Test a local harmless script if desired. Cancellation does not kill already-launched processes.
7. Verify startup, tray, backups, smart profiles, DPI tracking and emergency stop as before.

## Build checks

173 existing tests + 40 new tests (213 total). Tests use fake keyboard/mouse/driver, and simulated launch subprocess calls. PySide6 is not available in the build environment: actual GUI rendering, Windows input hooks, registry operations and hardware behavior are not tested here. No new dependencies. Core interception.py, filter_session.py, input_policy.py, and the Engine.capture implementation are unchanged. The archive deliberately contains the full application source including the v0.9.4.1 UI fixes to avoid partial patch mismatches.
