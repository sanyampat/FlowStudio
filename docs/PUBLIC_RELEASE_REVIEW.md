# v1.0.2 release sign-off — NOT CLEARED

Complete for the exact installer candidate. A successful build, a free price and a passing test suite are not redistribution permission. Do not publish the binary or describe it as cleared while any required item is unresolved.

## Build identity

| Evidence | Value (maintainer fills in) |
| --- | --- |
| Git commit and clean working tree | Pending |
| Installer SHA-256 and filename | Pending |
| Dependency inventory SHA-256 | Pending |
| Exact Python and compiler versions | Pending |
| Review date and reviewer | Pending |
| Scope (noncommercial / personal community) | Pending |

## Component evidence

For **every delivered component**, record exact file(s), upstream release/version, selected license, notice path, source artifact/link and source/replacement steps. The generated inventory covers payload files before review materials are copied; its package list describes the build environment, not a definitive list of embedded code. Use PyInstaller's analysis TOC and xref, inspect the actual payload, installer engine and native runtimes. Do not publish absolute paths in build logs. Inspect the final installer contents separately. Collect missing notices manually. Keep exact source archives and checksums for versions shipped, not just latest upstream links.

| Component | Upstream reference | Review/action |
| --- | --- | --- |
| Project source and graphics | Repository and commit | Confirm rights and adopt license (MIT draft in docs). No old product photograph. |
| Interception (external) | https://github.com/oblitum/Interception | No binary shipped. Confirm private DirectIO compatibility workaround with upstream given API-only communication language, and the consent-based download and visible official installer invocation given the commercial license discussion of embedded silent installation; seek written permission if uncertain. Confirm noncommercial use scope. |
| Qt Core/Gui/Widgets/Svg, plugins, Shiboken/PySide6 | https://doc.qt.io/qtforpython-6/licenses.html ; https://www.qt.io/development/open-source-lgpl-obligations | Determine actual modules and licensing; include full applicable texts, copyright notices, corresponding source/access and replacement/rebuild rights. Verify no incompatible GPL-only components. Inspect Qt third-party notices for native libraries/plugins. |
| pynput and dependencies | https://github.com/moses-palmer/pynput | Confirm exact LGPL terms and include required source/notices. Frozen modules may need a reproducible rebuild/relink path with modified versions. |
| HIDAPI / Python wrapper | https://github.com/trezor/cython-hidapi ; https://github.com/libusb/hidapi | Record selected applicable licenses, native code and notices for exact binaries. |
| Python | https://docs.python.org/3/license.html | Exact runtime and bundled third-party notices. |
| PyInstaller bootloader | https://pyinstaller.org/en/stable/license.html | Confirm bootloader exception and applicable notices. |
| Inno Setup generated installer | https://jrsoftware.org/inno-setup/purchase | Review exact compiler terms, generated installer notices and scope. |
| Other dependencies and VC/runtime DLLs | Exact upstream sources | Determine obligations and redistributable status separately. |

## Replacement and source provisions (review before distribution)

The build is one-folder, not a single compressed executable bundle. Users should be able to rebuild the application from the exact tagged project source and exact dependency versions; publish build requirements, dependency lock and build instructions. For libraries shipped under LGPL, review the applicable license and provide the required corresponding source or permitted source-access mechanism, sufficient materials/tools for replacing or relinking with modified compatible libraries, and instructions for testing modified builds. Do not prohibit modification for personal use or reverse engineering for debugging library modifications as applicable. In one-folder mode, compatible Qt shared-library replacements can be tested with FLOW fully quit, from a separate copy of the application folder. Frozen Python dependencies may require rebuilding from modified source instead of file replacement; verify the selected license obligations and demonstrate that path. These are proposed procedures, not a determination that a particular license is satisfied. Include the actual materials with the distribution or via a legally sufficient source-access method; links to general homepages alone are not enough.

## Gates

- [ ] Owner approved project source license and verified asset/source provenance.
- [ ] External Interception terms and DirectIO permission reviewed and resolved.
- [ ] Actual payload plus generated installer and notices reviewed; no driver binaries.
- [ ] Each shipped library has correct notices, license and corresponding source/replacement provisions where applicable.
- [ ] Exact build versions, required materials and source artifacts archived; rebuild/replacement tested.
- [ ] Clean Windows x64 setup (network failure, archive rejection, no DLL, wrong DLL, receiver absent, already installed, partial install, UAC decline, missing driver installation, restart gate and successful check) validated.
- [ ] First-launch and failed setup never activate the engine; normal profiles, gestures, radial menus, cancellation, emergency stop and reconnect tested.
- [ ] Upgrade/uninstall preserves user data; uninstall never removes the external driver; startup only by opt-in.
- [ ] Candidate unsigned status disclosed, installer hash generated from final bytes, release notes accurate.
- [ ] Maintainer explicitly approves publication of this exact artifact after review.

If unsure about licensing, obtain qualified advice. If the DirectIO path cannot be cleared, do not publish it as a distribution-ready backend; a separately designed and validated API-only backend or explicit upstream permission is needed.
