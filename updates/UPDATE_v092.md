# FLOW Studio v0.9.2 — Live DPI

Apply this patch to a working v0.9.1 installation while FLOW Studio is closed. Back up your project first. No new dependencies, driver changes, or profile format changes. Run `python main.py`.

Open Device and enable **live DPI monitoring**. Wait for “Waiting for a physical DPI change,” then press the physical DPI button. The highlighted stage updates in response to an unsolicited `B5 66 ...` packet. Initial stage remains unknown, including after a reconnect, until a new valid event arrives. Duplicate consecutive events are ignored; status responses and `0x67` notifications cannot change the displayed stage. Nominal DPI numbers (400, 800, 1600, 2400, 3200) are inferred from the advertised steps and observed colour sequence, not independently measured.

Monitoring is opt-in for the current session; no HID writes are issued by passive monitoring. If you separately request a battery sample or enable periodic status requests, the monitor serializes the previously tested B5 01 request on its existing handle. The battery byte remains unverified. Polling and live monitoring pause during macro recording; the stage resets when the listener restarts. On a receiver change, the old worker stops and the new listener drains its initial queued reports. If the listener errors, it disables itself; check the Activity log and re-enable manually. On close, retry if the HID worker has not finished.

Test with battery polling disabled first: cycle through all five stages twice. Then try one status request and check that the displayed stage remains unchanged. Disconnect/reconnect the receiver and verify that stage starts unknown again. Test macros, profiles, gestures, and emergency stop afterward.

No software DPI writes, battery calibration, or onboard programming are implemented. The interception/gesture engine and the v0.9.1 fast-start option are unchanged. The supplied passive log records 11 DPI notifications (10 distinct transitions), one duplicate, two full cycles, one post-ready 0x67 event, and no outgoing commands. Automated tests use simulated HID transport; Windows Qt rendering and combined monitoring on physical hardware remain untested.
