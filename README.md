<p align="center"><img src="docs/branding/banner.png" alt="FLOW Studio — Your mouse. Your workflow." width="100%"></p>

<p align="center">
  <img alt="Version 1.0.0" src="https://img.shields.io/badge/version-1.0.0-8acb50">
  <img alt="Windows x64" src="https://img.shields.io/badge/platform-Windows%20x64-3478bd">
  <img alt="Python 3.12" src="https://img.shields.io/badge/Python-3.12-3776AB">
  <img alt="Hardware validation" src="https://img.shields.io/badge/hardware-one%20PC%20validated-8acb50">
</p>

# FLOW Studio

Your mouse. Your workflow. An independent desktop companion for the Amkette XS Flow wireless mouse, designed for productivity, creative work and custom automation. No official affiliation with Amkette.

**[Windows download / installation](docs/INSTALL.md)** · [Macro gallery](community/README.md) · [Troubleshooting](docs/TROUBLESHOOTING.md) · [Contribute](CONTRIBUTING.md)

> **Release status:** the original v1.0 installer passed 13/13 checks on the developer's Windows 11 x64 PC. This public-source preparation uses that build and its Windows hotfix, with an original schematic instead of the product photo. The revised public bundle needs a fresh Windows check. Installer redistribution is pending dependency and asset licensing review; until then, build locally using the official driver DLL.

## What can it do?

| Feature | Description |
|---|---|
| Device-specific button mapping | Target the supported receiver rather than every keyboard and mouse. |
| Macro Studio | Compose shortcuts, delays, text, key holds, clicks, scrolling, repeat sequences and optional local launches. |
| Smart profiles | Change assignments based on the foreground application. |
| Gestures | Tap, hold, double press, chords, directional gestures and hold-to-repeat. |
| Radial quick actions | Hold a supported button, select one of eight directions, release to execute. |
| Hardware intelligence | Opt-in observation of physical DPI changes; battery readings experimental. |
| Diagnostics | CPU, working set, internal processing time, job outcomes, local rotating logs and recovery controls. |
| Background operation | Tray controls, opt-in startup and emergency stop. |

## Getting started

1. Check [compatibility and installation](docs/INSTALL.md). This software requires the legacy Interception input filter for remapping. Obtain it only from its [official release page](https://github.com/oblitum/Interception/releases); FLOW does not install the kernel driver itself.
2. Open FLOW Studio, verify exactly one matching receiver, and assign a harmless macro in a scratch application such as Notepad.
3. Save, explicitly enable device-specific interception, then click **Start engine**. Try a short tap or configure a radial menu. Stop before modifying mappings.

```text
text Hello from FLOW Studio!
wait 250
key enter
```

**Emergency stop:** Ctrl + Alt + F12. If input becomes unreliable, stop using the engine, quit normally if possible, and follow the [recovery guide](docs/TROUBLESHOOTING.md). Never weaken Windows security to install a legacy driver.

## Compatibility

- Target: Amkette XS Flow in 2.4 GHz USB receiver mode, VID `32C2`, PID `0066` (one keyboard and one mouse interface).
- Validated on one Windows 11 x64 machine; wider Windows versions, different firmware, Bluetooth remapping, ARM64 and other mice are not validated.
- DPI stage detection is observational; nominal values are inferred, not calibrated. Battery accuracy and software DPI writes are not supported claims. No onboard programming.
- Recording is opt-in and temporarily observes supported input globally. Do not record passwords or confidential content. Macro cancellation does not undo completed external actions.

## Build from source

Windows x64, Python 3.12, and the official x64 API DLL are required. Install dependencies in a virtual environment, place the DLL at `driver/x64/interception.dll`, then run `python main.py`. See [Windows build instructions](INSTALL_WINDOWS.md) for the installer builder, tests and rollback.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -q
.\.venv\Scripts\python.exe main.py
```

Tests use simulated input and do not require installing a kernel driver. They do not establish compatibility on every PC.

## Explore and contribute

- [Architecture and development](docs/ARCHITECTURE.md)
- [Community macro gallery](community/README.md)
- [Version history](CHANGELOG.md)
- [Contribution guide](CONTRIBUTING.md) and [security reporting](SECURITY.md)
- [Third-party licenses and publication gates](THIRD_PARTY.md) · [Maintainer publication guide](docs/PUBLISHING.md)

The source-license decision is pending maintainer approval; see [licensing](docs/LICENSING.md). Third-party components retain their own terms. No remote telemetry service is used by FLOW's diagnostics; exports are voluntary. Review exports before sharing.
