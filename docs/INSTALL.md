# Install FLOW Studio

## Windows download

**Installer publication is pending.** For now, use the [local build guide](../INSTALL_WINDOWS.md). The maintainer will add a release link here only after completing the [binary distribution gates](LICENSING.md). Do not download unofficial repacks.

## Requirements

Windows x64, matching 2.4 GHz receiver (32C2:0066), compatible legacy Interception driver. One Windows 11 PC was validated; this is not a Windows certification. No Bluetooth remapping or other mouse support is claimed. A source build additionally requires Python 3.12 x64; packaged normal use does not require Python.

## Driver first

Keep a spare input device and recovery access available. Read [SETUP_DRIVER.md](../SETUP_DRIVER.md) and the [official Interception release](https://github.com/oblitum/Interception/releases/tag/v1.0.1). If already working, do not reinstall. FLOW offers to download the pinned official archive and verify its hashes, then checks your driver. Only if the driver appears missing can you approve the elevated official installer. Restart Windows manually, reopen FLOW, and verify the receiver. Manual/offline setup remains available. Do not bypass security or driver signing protections. Neither driver nor API DLL is included in the installer payload.

## Install a cleared release when available

Quit all earlier FLOW versions using the tray. Disable their startup/auto-engine options and back up `%LOCALAPPDATA%\FlowStudio`. Download the Windows installer and `SHA256SUMS.txt` from the project's GitHub Releases page. Verify `Get-FileHash .\FLOW_Studio_1.0.2_Setup_x64.exe -Algorithm SHA256` matches the published hash; it checks integrity, not identity. The original installer was unsigned; inspect any Windows security warning and do not bypass blocks. Run setup, choose optional shortcut, open FLOW. In the setup wizard click Set up required components and follow the prompts. No macros are activated by the wizard. The per-user installer leaves the kernel driver and your existing data alone.

## First macro

In Button Mapping, choose Side X1, enter `text FLOW_TEST`, and save. Open Notepad, enable the device-specific consent and start the engine. Confirm the selected receiver button types the text and other devices retain normal behavior. Test Ctrl+Alt+F12 before enabling background automation. Stop the engine before unplugging or editing profiles. Do not enable automatic startup until tested.

## Uninstall

Quit using the tray, then Settings > Apps > Installed apps > FLOW Studio > Uninstall. Data remains under `%LOCALAPPDATA%\FlowStudio`; back it up before removing it manually. Driver removal is separate and can affect other utilities; use the official driver rollback procedure only when appropriate.
