# FLOW Studio v0.9.6 — Radial Quick Actions

Cumulative source update based on v0.9.5. Quit FLOW Studio using its tray menu,
back up the project, then extract this archive into the existing project root.
Keep the existing `.venv` and `driver` directory. Run `python main.py` as usual.
No new packages or driver changes.

## First test (Notepad)

1. Open **Radial menu**. Select a saved profile (Default is fine), choose Side X2,
   hold threshold 450 ms and movement dead zone 150 counts.
2. Choose N, set the label to `North`, script to `text NORTH`, then Save slot + trigger.
   Choose E, set the label to `East`, script to `text EAST`, then save.
3. Check Enable radial menus for this session. Enable device-specific interception,
   start the engine (run optional manual verification if necessary), then focus Notepad.
4. Hold Side X2 until the wheel appears. Move upward or right while still holding.
   The assigned wedge should highlight. Release to run the assigned macro. Release in
   the center or in an unassigned direction to cancel. Try a short tap and verify its
   existing normal mapping or native click. Try moving back to center before release.
5. Alt+Tab while the menu is open and release: no radial macro should run. Test the
   tray pause and Ctrl+Alt+F12 emergency stop. Verify the overlay disappears.

## Behavior and limitations

- Up to eight macros per saved profile, including library macro copies. One radial
  trigger per profile: Side X1, Side X2 or Middle click. A radial trigger cannot share
  that button with any enabled advanced gesture, including two-button combinations.
  Other buttons keep their gesture rules. Short taps keep the existing normal mapping
  or replay a native click; native hold/drag semantics are not preserved on the radial
  trigger while radial mode is enabled.
- The overlay is a non-activating, input-transparent Qt Tool window. Selection uses
  accumulated relative receiver counts **after the menu opens**, not pointer pixels.
  The pointer moves normally. The overlay is clamped to the current screen. The
  physical pointer and wedge may differ due to cursor acceleration, DPI scaling or
  screen edges; watch the wedge highlight and tune the dead zone.
- Radial macros run only on release, for the foreground window captured at press time,
  and only after the overlay has painted at least once. A focus change, 15-second
  timeout, Cancel macros, engine stop or an intercepted second side/middle-button
  press cancels the menu. Foreground protection is best-effort, not an atomic OS guard.
- Uses the existing advanced job queue, launch permissions and cancellation/cleanup.
  No radial macros are preinstalled. Configuration is opt-in each session; settings
  are stored in `%LOCALAPPDATA%\FlowStudio\radial_profiles.json`. Save each slot before
  changing directions or profiles. Empty menus are not stored.
- All preexisting core files are unchanged. Radial mode requests the same experimental
  movement filter as directional gestures and may affect pointer latency on some systems.
  Disable radial menus if problems occur. Does not implement new hardware writes.
- 213 previous + 27 new automated tests passed locally. Qt/Windows rendering, focus
  behavior, real device routing and high-DPI/multi-monitor behavior need physical testing.

## Automated/local validation

`python -m unittest discover -s tests -q` (simulated input and device operations)

`python -m tools.ui_smoke` (requires PySide6, uses temporary settings, no hardware IO)
