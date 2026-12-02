[CmdletBinding()]
param(
    [string]$PythonExe = "",
    [string]$Iscc = "",
    [string]$OutputDir = "",
    [switch]$AppOnly
)
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
if ($env:OS -ne 'Windows_NT') { throw 'Build on Windows x64, not Linux.' }
if ($env:PROCESSOR_ARCHITECTURE -eq 'ARM64' -or $env:PROCESSOR_ARCHITEW6432 -eq 'ARM64') { throw 'ARM64 is not supported by this driver release.' }
function Invoke-Checked([string]$Program, [string[]]$Arguments) {
    & $Program @Arguments
    if ($LASTEXITCODE -ne 0) { throw "$Program failed with exit code $LASTEXITCODE" }
}
if (-not $AppOnly) {
    if (-not $Iscc) {
        $cmd = Get-Command ISCC.exe -ErrorAction SilentlyContinue
        if ($cmd) { $Iscc = $cmd.Source }
        else {
            $roots = @($env:ProgramFiles, ${env:ProgramFiles(x86)}, (Join-Path $env:LOCALAPPDATA 'Programs')) | Where-Object { $_ }
            foreach ($root in $roots) {
                foreach ($dir in @('Inno Setup 6','Inno Setup 7')) {
                    $candidate = Join-Path $root "$dir\ISCC.exe"
                    if (Test-Path -LiteralPath $candidate -PathType Leaf) { $Iscc = $candidate; break }
                }
                if ($Iscc) { break }
            }
        }
    }
    if (-not $Iscc -or -not (Test-Path -LiteralPath $Iscc -PathType Leaf)) { throw 'Install Inno Setup 6.3+ (https://jrsoftware.org/isdl.php), or pass -Iscc with the full path to ISCC.exe. Use -AppOnly to build just the application.' }
    $Iscc = (Resolve-Path -LiteralPath $Iscc).Path
}
$venv = Join-Path $PSScriptRoot '.public-build-venv'
$buildPython = Join-Path $venv 'Scripts\python.exe'
if (-not (Test-Path -LiteralPath $buildPython)) {
    if ($PythonExe) {
        Invoke-Checked $PythonExe @('-m','venv',$venv)
    } else {
        $py = (Get-Command py.exe -ErrorAction Stop).Source
        Invoke-Checked $py @('-3.12','-m','venv',$venv)
    }
}
Invoke-Checked $buildPython @('packaging/check_environment.py')
Write-Host 'Installing build dependencies in .public-build-venv (your existing .venv is unchanged).'
Invoke-Checked $buildPython @('-m','pip','install','-r','requirements-build.txt')
Invoke-Checked $buildPython @('-m','unittest','discover','-s','tests','-q')
# The optional Qt smoke check is intentionally not run by the unattended build:
# it creates windows and depends on desktop/window-manager behavior.
Write-Host 'Building standalone Windows application...'
Invoke-Checked $buildPython @('-m','PyInstaller','--noconfirm','--clean','--onedir','--windowed','--noupx','--name','FlowStudio','--icon','assets/flow.ico','--version-file','packaging/FlowStudio.version.txt','--add-data','assets:assets','--hidden-import','pynput.keyboard._win32','--hidden-import','pynput.mouse._win32','--hidden-import','pynput._util.win32','--hidden-import','hid','main.py')
$dist = Join-Path $PSScriptRoot 'dist\FlowStudio'
foreach ($name in @('README.md','SETUP_DRIVER.md','INSTALL_WINDOWS.md','THIRD_PARTY.md')) { Copy-Item -LiteralPath $name -Destination $dist -Force }
Copy-Item -LiteralPath 'docs\LICENSING.md' -Destination (Join-Path $dist 'LICENSING.md') -Force
if (Test-Path -LiteralPath 'LICENSE') { Copy-Item -LiteralPath 'LICENSE' -Destination $dist -Force }
$exe = Join-Path $dist 'FlowStudio.exe'
Invoke-Checked $buildPython @('packaging/check_pe.py',$exe)
foreach ($relative in @('_internal\assets\xs_flow.png','_internal\assets\flow.ico','_internal\assets\chevron.svg')) {
    if (-not (Test-Path -LiteralPath (Join-Path $dist $relative))) { throw "Missing packaged resource: $relative" }
}
# Use a fresh output folder so stale binaries/notices cannot leak into a release.
if (-not $OutputDir) { $OutputDir = Join-Path $PSScriptRoot ('release\candidate-' + [Guid]::NewGuid().ToString('N')) }
$OutputDir = [System.IO.Path]::GetFullPath($OutputDir)
if (Test-Path -LiteralPath $OutputDir) { $OutputDir = Join-Path $OutputDir ('candidate-' + [Guid]::NewGuid().ToString('N')) }
New-Item -ItemType Directory -Path $OutputDir -Force | Out-Null
$review = Join-Path $OutputDir 'compliance-review'
Invoke-Checked $buildPython @('packaging/dependency_inventory.py',$dist,$review)
Copy-Item -LiteralPath $review -Destination (Join-Path $dist 'compliance-review') -Recurse
& $buildPython -m pip freeze | Set-Content -Encoding UTF8 (Join-Path $OutputDir 'build-dependencies.txt')
if ($LASTEXITCODE -ne 0) { throw 'Could not record build dependencies.' }
Copy-Item -LiteralPath 'docs\PUBLIC_RELEASE_REVIEW.md' -Destination $OutputDir
if (-not $AppOnly) {
    Write-Host 'Compiling unsigned installer candidate (not cleared for distribution)...'
    Invoke-Checked $Iscc @("/O$OutputDir",'packaging\FlowStudio.iss')
    $setup = Join-Path $OutputDir 'FLOW_Studio_1.0.2_Setup_x64.exe'
    if (-not (Test-Path -LiteralPath $setup -PathType Leaf)) { throw 'Installer output not found.' }
    Get-FileHash -LiteralPath $setup -Algorithm SHA256 | ForEach-Object { "$($_.Hash)  FLOW_Studio_1.0.2_Setup_x64.exe" } | Set-Content -Encoding ASCII (Join-Path $OutputDir 'SHA256SUMS.txt')
    Write-Host "Installer candidate: $setup"
}
Write-Host "Standalone app: $exe"
Write-Host "Review materials: $OutputDir"
Write-Host 'Build complete for local validation only. Complete the redistribution and Windows test gates before publishing.'
