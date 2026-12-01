[CmdletBinding()]
param(
    [string]$DriverDll = "",
    [string]$PythonExe = "",
    [string]$Iscc = "",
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
if (-not $DriverDll) { $DriverDll = Join-Path $PSScriptRoot 'driver\x64\interception.dll' }
if (-not (Test-Path -LiteralPath $DriverDll -PathType Leaf)) { throw 'Supply -DriverDll pointing to the official x64 interception.dll from your working installation.' }
$DriverDll = (Resolve-Path -LiteralPath $DriverDll).Path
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
$venv = Join-Path $PSScriptRoot '.build-venv'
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
Invoke-Checked $buildPython @('packaging/check_pe.py',$DriverDll)
Write-Host 'Installing build dependencies in .build-venv (your existing .venv is unchanged).'
Invoke-Checked $buildPython @('-m','pip','install','-r','requirements-build.txt')
Invoke-Checked $buildPython @('-m','unittest','discover','-s','tests','-q')
# The optional Qt smoke check is intentionally not run by the unattended build:
# it creates windows and depends on desktop/window-manager behavior.
Write-Host 'Building standalone Windows application...'
Invoke-Checked $buildPython @('-m','PyInstaller','--noconfirm','--clean','--onedir','--windowed','--noupx','--name','FlowStudio','--icon','assets/flow.ico','--version-file','packaging/FlowStudio.version.txt','--add-data','assets:assets','--hidden-import','pynput.keyboard._win32','--hidden-import','pynput.mouse._win32','--hidden-import','pynput._util.win32','--hidden-import','hid','main.py')
$dist = Join-Path $PSScriptRoot 'dist\FlowStudio'
$driverDir = Join-Path $dist '_internal\driver\x64'
New-Item -ItemType Directory -Force -Path $driverDir | Out-Null
Copy-Item -LiteralPath $DriverDll -Destination (Join-Path $driverDir 'interception.dll') -Force
foreach ($name in @('README.md','SETUP_DRIVER.md','INSTALL_WINDOWS.md','THIRD_PARTY.md')) { Copy-Item -LiteralPath $name -Destination $dist -Force }
$exe = Join-Path $dist 'FlowStudio.exe'
Invoke-Checked $buildPython @('packaging/check_pe.py',$exe)
foreach ($relative in @('_internal\assets\xs_flow.png','_internal\assets\flow.ico','_internal\assets\chevron.svg','_internal\driver\x64\interception.dll')) {
    if (-not (Test-Path -LiteralPath (Join-Path $dist $relative))) { throw "Missing packaged resource: $relative" }
}
New-Item -ItemType Directory -Path 'release' -Force | Out-Null
& $buildPython -m pip freeze | Set-Content -Encoding UTF8 'release\build-dependencies.txt'
if ($LASTEXITCODE -ne 0) { throw 'Could not record build dependencies.' }
if (-not $AppOnly) {
    Write-Host 'Compiling installer...'
    Invoke-Checked $Iscc @('packaging\FlowStudio.iss')
    $setup = Join-Path $PSScriptRoot 'release\FLOW_Studio_1.0.0_Setup_x64.exe'
    if (-not (Test-Path -LiteralPath $setup -PathType Leaf)) { throw 'Installer output not found.' }
    Get-FileHash -LiteralPath $setup -Algorithm SHA256 | ForEach-Object { "$($_.Hash)  FLOW_Studio_1.0.0_Setup_x64.exe" } | Set-Content -Encoding ASCII 'release\SHA256SUMS.txt'
    Write-Host "Installer: $setup"
}
Write-Host "Standalone app: $exe"
Write-Host 'Build complete. Quit any existing FLOW Studio and perform the Windows validation checklist before relying on the release.'
