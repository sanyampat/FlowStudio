# FLOW Studio 1.0.0 Windows build hotfix

Quit FLOW Studio before applying. Extract into the existing FlowStudio V1 build folder and replace app_settings.py and tests/test_application_settings.py. Do not extract into the installed application or delete .build-venv.

Changes: strictly increasing backup filename timestamps even when the wall clock repeats or moves backwards; the startup command test now compares canonical resolved paths, retaining its quoting assertions. Existing backup filenames and recovery ordering remain compatible. Past backups with tied timestamps cannot be retroactively ordered with certainty.

Run in the same PowerShell session:

    .\.build-venv\Scripts\python.exe -m unittest discover -s tests -q
    .\Build-Windows.ps1 -DriverDll "$env:USERPROFILE\Desktop\FlowStudio\driver\x64\interception.dll"

279 tests passed in the Linux build environment, including two new deterministic tests for equal timestamps and backward clock changes. Native Windows build not yet verified. The original build script and driver/engine files are not changed.
