<p align="center">
  <img src="docs/branding/banner.png" alt="FLOW Studio — Your mouse. Your workflow." width="100%">
</p>

<p align="center">
  <a href="https://github.com/sanyampat/FlowStudio/releases"><img src="https://img.shields.io/badge/version-1.0.2-8acb50?style=flat-square" alt="Version 1.0.2 candidate"></a>
  <img src="https://img.shields.io/badge/Windows-x64-0078D4?style=flat-square" alt="Windows x64">
  <img src="https://img.shields.io/badge/Python-3.12-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python 3.12">
  <img src="https://img.shields.io/badge/UI-PySide6-41CD52?style=flat-square&logo=qt&logoColor=white" alt="PySide6">
  <a href="https://github.com/sanyampat/FlowStudio/actions/workflows/tests.yml"><img src="https://github.com/sanyampat/FlowStudio/actions/workflows/tests.yml/badge.svg?branch=main" alt="Regression tests"></a>
  <a href="https://github.com/sanyampat/FlowStudio/stargazers"><img src="https://img.shields.io/github/stars/sanyampat/FlowStudio?style=flat-square" alt="GitHub stars"></a>
</p>

<h1 align="center">FLOW Studio</h1>
<p align="center"><b>Your mouse. Your workflow.</b></p>
<p align="center">An independent Windows companion for the Amkette XS Flow wireless mouse.<br>Remap buttons, build powerful macros and automate everyday workflows.</p>

<p align="center">
  <a href="https://github.com/sanyampat/FlowStudio/releases"><img src="https://img.shields.io/badge/Windows-Releases-8acb50?style=for-the-badge&logo=windows&logoColor=white" alt="Windows releases"></a>
</p>
<p align="center">
  <a href="docs/INSTALL.md">Installation</a> · <a href="community/README.md">Macro Gallery</a> · <a href="docs/TROUBLESHOOTING.md">Troubleshooting</a> · <a href="https://github.com/sanyampat/FlowStudio/issues">Report a Bug</a>
</p>

> **Release status — v1.0.2:** The Windows x64 installer has been built and passed 8 of 10 developer-PC validation checks, including installation, launch, button-map alignment, receiver verification, macros, radial menus and emergency stop. Automatic driver installation and existing-driver detection are not yet hardware-verified. Public installer publication is pending clean-machine validation, third-party licensing and artwork permission review. See [release review](docs/PUBLIC_RELEASE_REVIEW.md).

## Why FLOW Studio?

FLOW Studio started as a personal project to give the Amkette XS Flow more customization options. It has since grown into a desktop automation suite built around device-specific input interception, reusable macros, application-aware profiles and a floating radial menu.

The goal is simple: make everyday shortcuts and repetitive workflows accessible directly from the mouse, without globally remapping other keyboards and mice.

## Features

| Feature | What you can do |
| --- | --- |
| Device-specific remapping | Assign actions to supported receiver buttons and horizontal scrolling while preserving unrelated input devices. |
| Macro Studio | Build keyboard shortcuts, text sequences, waits, key holds, mouse clicks, scrolling, repeat sequences and optional local application/script launches. |
| Input recording | Record keyboard shortcuts or individual key and mouse actions with timing; edit them before saving. |
| Smart profiles | Automatically switch mappings based on the foreground application. |
| Advanced gestures | Assign tap, long press, double press, chords, directional gestures and hold-to-repeat actions to supported buttons. |
| Radial quick actions | Hold a button, select one of eight directions and release to run the selected macro. |
| Hardware intelligence | Observe physical DPI stage changes through opt-in HID monitoring. |
| Performance diagnostics | Monitor CPU usage, working set, internal processing and queue latency, macro outcomes and worker health. |
| Background operation | Use the system tray, optional startup, controlled receiver recovery and emergency stop. |
| Guided driver setup | Download and verify the official Interception package, configure its DLL, request elevation for installation when needed and check after restart. Fresh-install hardware validation is pending. |
| Windows packaging | Build a standalone x64 application and installer; preserve existing user data when upgrading. |

## Screenshots

A closer look at the FLOW Studio desktop experience.

### Button Mapping

<p align="center">
  <img src="docs/screenshots/button-mapping.png" alt="FLOW Studio — interactive numbered mouse button map and macro assignments" width="100%">
</p>

### Workspace gallery

<table>
  <tr>
    <td width="50%" align="center"><b>Macro Studio</b><br><a href="docs/screenshots/macro-studio.png"><img src="docs/screenshots/macro-studio.png" alt="Visual macro builder" width="100%"></a><br><sub>Build, record and edit reusable action sequences.</sub></td>
    <td width="50%" align="center"><b>Smart Profiles</b><br><a href="docs/screenshots/smart-profiles.png"><img src="docs/screenshots/smart-profiles.png" alt="Application-specific profiles" width="100%"></a><br><sub>Switch mappings automatically with your active application.</sub></td>
  </tr>
  <tr>
    <td align="center"><b>Advanced Gestures</b><br><a href="docs/screenshots/gestures.png"><img src="docs/screenshots/gestures.png" alt="Advanced mouse gesture configuration" width="100%"></a><br><sub>Configure holds, double presses, chords and directional actions.</sub></td>
    <td align="center"><b>Radial Quick Actions</b><br><a href="docs/screenshots/radial-menu.png"><img src="docs/screenshots/radial-menu.png" alt="Radial quick action menu" width="100%"></a><br><sub>Eight directions. One button. Your shortcuts.</sub></td>
  </tr>
  <tr>
    <td align="center"><b>Hardware Intelligence</b><br><a href="docs/screenshots/hardware.png"><img src="docs/screenshots/hardware.png" alt="Device and hardware monitoring" width="100%"></a><br><sub>Monitor receiver information and physical DPI stages.</sub></td>
    <td align="center"><b>Performance &amp; Diagnostics</b><br><a href="docs/screenshots/diagnostics.png"><img src="docs/screenshots/diagnostics.png" alt="Performance and diagnostics workspace" width="100%"></a><br><sub>Inspect processing latency, resource use and macro outcomes.</sub></td>
  </tr>
  <tr>
    <td colspan="2" align="center"><b>Application Settings</b><br><a href="docs/screenshots/settings.png"><img src="docs/screenshots/settings.png" alt="Application and background operation settings" width="70%"></a><br><sub>Manage startup, tray behavior and driver setup.</sub></td>
  </tr>
</table>

<!-- Optional: uncomment this section once docs/screenshots/radial-demo.gif has been uploaded.
### Radial menu in action

<p align="center">
  <img src="docs/screenshots/radial-demo.gif" alt="Demonstration of FLOW Studio radial quick actions" width="80%">
</p>
-->

## Radial Quick Actions

Turn a supported side button or middle click into an eight-direction shortcut menu:

1. Assign the radial trigger and up to eight actions in the Radial menu workspace.
2. Hold the trigger until the overlay appears.
3. Move toward an action to highlight it, then release to execute.

A short tap keeps its normal mapping. Return to the center to cancel. Menus can be customized per profile for coding, editing or general productivity.

## Getting started

### Requirements

- Windows x64; one Windows 11 x64 PC has been hardware-validated.
- Amkette XS Flow in **2.4 GHz USB receiver mode**, VID `32C2`, PID `0066`.
- Compatible Interception driver and official x64 API DLL. See [driver setup](SETUP_DRIVER.md) for the exact required DLL and installation instructions.
- Python 3.12 x64 for local source builds. A packaged application does not require Python for ordinary use; Python-script macros need an external interpreter.

Bluetooth remapping, other mouse models, ARM64, and broader Windows/firmware compatibility have not been validated. The legacy kernel driver is a separate prerequisite; the guided setup can download and run its official installer with explicit consent and administrator approval.

### Installation

1. Read the [installation guide](docs/INSTALL.md) and [driver setup guide](SETUP_DRIVER.md).
2. Follow the [Windows build guide](INSTALL_WINDOWS.md) to build and install locally while public binaries are pending.
3. Open FLOW Studio and select **Set up required components** in the first-launch wizard. It is designed to obtain the verified package from the [official Interception release](https://github.com/oblitum/Interception/releases/tag/v1.0.1), configure the DLL and request approval for driver installation if needed. If your driver already works, do not reinstall it. Do not bypass Windows security or driver-signing protections.
4. Restart Windows if prompted, complete the read-only receiver check, assign a harmless test macro, save, enable device-specific interception and manually start the engine.

Test in Notepad before using macros in other applications. **Emergency stop: `Ctrl + Alt + F12`.** Stop the engine before editing mappings or disconnecting the receiver. Keep a spare input device available during driver setup.

## Macro examples

**Copy to clipboard**

```text
key ctrl+c
```

**Repeat a message three times**

```text
repeat 3
text Hello from FLOW Studio!
key enter
wait 250
```

**Hold a key for one second**

```text
keydown shift
wait 1000
keyup shift
```

Explore more examples in the [community macro gallery](community/README.md). Only run trusted macros and scripts; recording is opt-in and temporarily observes supported input globally. Never record passwords or confidential content. Cancelling playback cannot undo actions already performed.

## Build from source

Open PowerShell on Windows x64:

```powershell
git clone https://github.com/sanyampat/FlowStudio.git
cd FlowStudio
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -q
```

Launch FLOW Studio, then use Set up required components via the setup wizard and complete the read-only receiver check described in [SETUP_DRIVER.md](SETUP_DRIVER.md):

```powershell
.\.venv\Scripts\python.exe main.py
```

To create a standalone Windows build, follow [INSTALL_WINDOWS.md](INSTALL_WINDOWS.md). The repository intentionally excludes driver binaries, virtual environments and compiled executables.

## Architecture

| Layer | Responsibility |
| --- | --- |
| `core/` | Device discovery, input interception, macro playback, gestures, radial routing and diagnostics. |
| `ui/` | PySide6 desktop interface and radial overlay. |
| `research/` | HID investigation and experimental hardware tools. |
| `tests/` | Regression and simulated-input tests. |
| `packaging/` | PyInstaller and Inno Setup build configuration. |
| `community/` | Reusable macro recipes. |

Read the [architecture documentation](docs/ARCHITECTURE.md) for details. GitHub Actions runs simulated regression tests on Windows and Linux; passing tests do not certify physical hardware compatibility.

## Project status & roadmap

- [x] Device-specific mapping and macro playback
- [x] Smart profiles and advanced gestures
- [x] Visual Macro Studio and radial quick actions
- [x] Observational DPI monitoring and diagnostics
- [x] Standalone Windows build validated on the developer's PC
- [x] v1.0.2 installer built and eight existing-setup checks passed
- [ ] Automatic driver installation and existing-driver detection hardware validation
- [ ] Public installer licensing, artwork permission and clean-machine validation
- [ ] Broader hardware and Windows compatibility testing
- [ ] More community macro recipes and real-world workflow demonstrations

DPI stages are observational and nominal values are inferred, not calibrated. Battery accuracy, software DPI writes and onboard programming are not supported claims. See the [changelog](CHANGELOG.md) for the complete development history.

## Community & contributing

Feedback, bug reports, macro recipes and compatibility reports are welcome.

- [Report a bug or request a feature](https://github.com/sanyampat/FlowStudio/issues).
- Read the [contribution guide](CONTRIBUTING.md) before proposing changes and the [code of conduct](CODE_OF_CONDUCT.md) before participating.
- Report vulnerabilities through the process in [SECURITY.md](SECURITY.md), not public issues.

If you find FLOW Studio useful, consider starring the repository. It helps other users discover the project.

## Privacy, licensing & credits

FLOW Studio diagnostics use local rotating logs, not a remote telemetry service. Diagnostic exports are voluntary; review them before sharing. The application stores user settings separately under `%LOCALAPPDATA%\FlowStudio`.

See [licensing and publication gates](docs/LICENSING.md) for the project license and remaining distribution requirements. Third-party components retain their own terms. See [THIRD_PARTY.md](THIRD_PARTY.md) for the dependency review and credits, including Interception, Qt/PySide6, HIDAPI and pynput. A public-source license does not automatically clear third-party binaries for redistribution.

Product artwork and screenshots containing it should be published only with appropriate redistribution rights.

FLOW Studio is an independent, unofficial project and is not affiliated with or endorsed by Amkette. All third-party names and trademarks belong to their respective owners.

---

<p align="center">Built for the way you work.<br><b>FLOW Studio</b> · <a href="https://github.com/sanyampat/FlowStudio">sanyampat/FlowStudio</a></p>
