# Publication and licensing gates

## Source publication

- Confirm the maintainer owns or can publish the project source and original artwork; inspect copied snippets and protocol research provenance, including credit to upstream projects where appropriate.
- Approve the proposed MIT license for original project code/graphics only, or choose another compatible license. `docs/LICENSE-MIT-PROPOSED.txt` is a draft, not an effective grant. Fill in the rights holder, rename it to `LICENSE` at repository root and update the README status only after approval. Public visibility without a license is not the same as open source.
- Do not publish the old mouse photograph, private captures, personal profiles, driver binaries or compiled builds in Git. The supplied schematic uses the existing anchor positions but is illustrative, not a measured device drawing.

## Binary release (not cleared)

Use [PUBLIC_RELEASE_REVIEW.md](PUBLIC_RELEASE_REVIEW.md) and the generated `compliance-review/` evidence for the exact candidate build.

- [ ] Verify every shipped third-party library and binary, not just direct pip dependencies. Record version, upstream link, hash, license and applicable source/notice obligations.
- [ ] Confirm the terms applicable to separately obtained Interception v1.0.1 the consent-based automatic download/visible installer invocation, and the DirectIO compatibility workaround with upstream. No DLL or kernel driver is shipped; do not represent this as upstream permission or blanket clearance.
- [ ] Verify Qt module licensing and all required notices/source/replacement provisions; verify pynput, HIDAPI, Python, PyInstaller, compiler and transitive runtime dependencies.
- [ ] Include applicable license texts, notices, source or required source-access materials and replacement/relink instructions in the actual delivered bundle. Confirm installer contents and license wording; do not merely link to this checklist.
- [ ] Rebuild from this clean repo with a documented, exact dependency inventory. Do not publish the original installer that contains the old photograph. If build packaging needs changes for license compliance, make and test them before release.
- [ ] Test on a fresh Windows x64 environment with a supported receiver and a spare keyboard/mouse. Verify driver setup, emergency stop, isolation, clean shutdown, uninstall and configuration preservation. Do not bypass security.
- [ ] Review unsigned installer warnings, consider signing; generate checksum from the actual public installer, attach release notes and notices. A hash is not publisher authentication.

The project is independent and not endorsed by Amkette. This document is not legal clearance; consult qualified counsel if uncertain, especially before commercial distribution.
