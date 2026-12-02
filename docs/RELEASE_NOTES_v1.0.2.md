# FLOW Studio v1.0.2 — Automatic driver setup candidate

**Local validation only; not cleared for public distribution.**

- Opt-in download of the pinned official Interception v1.0.1 ZIP, with SHA-256 verification of the archive, DLL and installer.
- Automatic configuration of the external x64 DLL. A working driver skips installation; detected or ambiguous partial installations are not repaired automatically.
- Explicit consent and Windows UAC for the visible official installer; no bundled driver assets, no security bypasses or automatic reboot.
- Persistent reboot verification using Windows CIM and a read-only receiver probe before engine activation. Manual/offline fallback retained.
- Existing macro, gesture, radial, smart-profile, diagnostics and preference functionality retained. No input routing code changed.

The original v1.0 personal release was hardware-validated. This candidate has not been tested on Windows. Follow `PUBLIC_RELEASE_REVIEW.md` before publication. Confirm upstream permission for automatic invocation and DirectIO, and complete Qt/other dependency obligations. Attach only the reviewed installer, checksum and required license/source materials.
