# Troubleshooting

| Symptom | What to check |
|---|---|
| Receiver not detected | Use 2.4 GHz USB mode, wake the mouse, and disconnect extra identical receivers. Never force a slot. |
| Driver missing | Use Settings > Driver setup. Download/verify the external DLL; if missing, approve official driver setup, restart and verify. No driver binary is present in the build. |
| Engine starts but no actions | Save the profile, enable consent, check foreground profile and Activity; verify input manually if needed. |
| Physical keyboard affected | Stop immediately with Ctrl+Alt+F12, quit, and report the issue. Do not continue using the engine. |
| Radial doesn't open | Use X1, X2 or middle, enable radial for the session, check profile and conflicting gestures. |
| DPI says unknown | Enable live monitoring and press physical DPI once. Battery is experimental. |
| Reconnect doesn't resume | Recovery is opt-in; needs full observed outage and clean worker exit. Manual pause, emergency stop or unknown errors disarm recovery. |
| App launch/script rejected | Explicit session permission is needed. Frozen Python scripts need FLOW_PYTHON_EXE pointing at trusted python.exe. |
| Installer compiler resource lock | Quit the app, check security protection history, retry only Inno Setup with a fresh output folder. Do not disable antivirus. |
| Invalid profile | Use Diagnostics > Restore latest valid profile backup after making your own backup. |

Diagnostics → Export saves a local JSON. Review before attaching it; avoid posting raw device IDs, paths, input recordings or personal information. The Activity view can contain names/errors. If a native driver stalls, the watchdog cannot guarantee cleanup. Stop using it, quit if possible, reboot if needed, and follow upstream rollback; use Windows recovery if input is disrupted.

If automatic installation reports registered, partial or unknown driver state, use the official manual guide; FLOW will not repair or reinstall automatically. If the restart gate is still present after a genuine Windows Restart, verify the CIM boot query is working and contact support rather than deleting the marker.
