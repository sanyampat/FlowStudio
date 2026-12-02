# Apply v1.0.2 to the existing FLOW Studio GitHub project

This cumulative update includes all v1.0.1 public-distribution changes. Extract into the root of the GitHub release kit (v1.0 or v1.0.1) and replace matching files. It does not replace README, CHANGELOG, LICENSE, .gitignore, screenshots or GitHub workflows. Back up or commit any local changes first, and quit the old installed app. Do not delete `.git` or personal profile data.

1. Ensure `.gitignore` includes `.public-build-venv/`, `driver_setup.json`, and `driver_reboot_pending.json`.
2. Open normal Windows PowerShell in the project root. Inspect `Build-Windows.ps1` and unblock that file if needed. Use your existing Python 3.12 x64 and Inno Setup installation.
3. Run `./Build-Windows.ps1 -OutputDir "$env:LOCALAPPDATA\FlowStudioPublicBuild"`. No `-DriverDll` argument. If output already exists a fresh candidate subfolder is created. See INSTALL_WINDOWS.md.
4. Keep the installer candidate private. Test your existing working driver first; automatic setup should download the DLL only if necessary and must not request administrator approval to reinstall a working driver. Do not uninstall your current driver just to test. Use a spare recovery-capable Windows environment for fresh driver installation testing.
5. Update the existing README badge/status to v1.0.2 candidate, append the changelog using `docs/RELEASE_NOTES_v1.0.2.md`, retain your screenshots. Review `git status --short` before committing. Keep the source/installer private until review is complete.

The complete source kit is available separately, with a refreshed stock README and CHANGELOG. Native Windows UAC, driver installation, GUI and reboot behavior require real testing. No binary is shipped in this ZIP. Consult THIRD_PARTY.md and docs/PUBLIC_RELEASE_REVIEW.md for outstanding legal/compatibility gates.
