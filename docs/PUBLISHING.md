# Publish to GitHub — maintainer checklist

This is a clean candidate source repository, not a published repository or cleared installer. Keep your working personal build separate. Review [LICENSING.md](LICENSING.md) before making anything public. Existing maintainers should apply the update to their existing Git working tree, not initialize another repository. Keep screenshots, README customizations and existing GitHub settings.

## 1. Create the repository

At https://github.com/new choose `FlowStudio` (or another name), initially **Private**, no generated README or gitignore. Description: `Unofficial Windows customization and automation for the Amkette XS Flow wireless mouse.` Suggested topics: `windows`, `mouse`, `automation`, `pyside6`, `macro`, `hid`, `productivity`, `radial-menu`. Do not select a license until you approve one. Upload `docs/branding/banner.png` as the social preview via Settings > General > Social preview. Enable Issues, Discussions and private vulnerability reporting as available.

## 2. Push the clean directory

Open PowerShell inside the extracted `FlowStudio_GitHub` directory (where README.md lives), not your old build directory. Install Git for Windows if necessary.

```powershell
git init
git add .
git status --short
git diff --cached --stat
# Inspect all staged files first. No binaries, private profiles or credentials.
git commit -m "Prepare FLOW Studio v1.0.1 community repository"
git branch -M main
$repo = Read-Host 'GitHub repository HTTPS URL (https://github.com/yourname/FlowStudio.git)'
git remote add origin $repo
git push -u origin main
```

Authenticate using Git Credential Manager or GitHub CLI; never put tokens in repository files. Open Actions and verify the Windows and Linux simulated test jobs. Add branch protection/rules if desired. Confirm code/asset rights, adopt an appropriate license (MIT draft included), then change repository visibility to Public if you choose. Add real, redacted screenshots following the screenshot guide.

## 3. Publish an installer only after clearance

Read [LICENSING.md](LICENSING.md) and [THIRD_PARTY.md](../THIRD_PARTY.md). Resolve all binary obligations and rebuild the public bundle with the validated packaging procedure in [INSTALL_WINDOWS.md](../INSTALL_WINDOWS.md). Do not reuse the old personal installer; it includes the original image. If your compliance approach changes packaging, retest. Inno may need a fresh output directory if antivirus temporarily locks files; inspect security history, do not disable it. Run the full Windows checklist. Complete `PUBLIC_RELEASE_REVIEW.md` against the actual candidate checksum and payload inventory. Save the exact build dependencies and required notices/source materials with release artifacts. The build script deliberately does not publish anything.

Generate checksum for the exact final installer in its output directory:

```powershell
$file = 'FLOW_Studio_1.0.1_Setup_x64.exe'
$hash = (Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash.ToLowerInvariant()
"$hash  $file" | Set-Content -Encoding ascii SHA256SUMS.txt
```

Commit final source/docs, then create a draft release in GitHub > Releases > Draft a new release. Tag `v1.0.1` at the exact build commit, title `FLOW Studio v1.0.1`, paste/update the draft release notes, attach installer, checksum and required notices/source artifacts. Publish only when reviewed. See https://docs.github.com/en/repositories/releasing-projects-on-github/managing-releases-in-a-repository.

Update README and INSTALL.md to state the actual release status and use the real download URL. Example: `https://github.com/YOUR_USERNAME/FlowStudio/releases/latest` (replace owner/repo; not a live link). The direct link for an exact tagged asset is `https://github.com/YOUR_USERNAME/FlowStudio/releases/download/v1.0.1/FLOW_Studio_1.0.1_Setup_x64.exe`. Do not claim downloads exist until uploaded. Update badges based on real results.

## 4. Grow the community

Pin an introductory discussion, ask for redacted hardware test results and invite gallery submissions. Keep unsupported hardware and legacy driver caveats prominent. Enable private security reporting before soliciting bug reports. Review contributions and never distribute unknown executables or macro scripts. Test releases on additional Windows machines before advertising broad compatibility.
