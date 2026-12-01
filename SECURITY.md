# Security policy

The current supported development baseline is v1.0.0; this is a small independent project, not an enterprise SLA. Legacy releases are historical.

Report input isolation failures, unexpected execution, unsafe cancellation, privacy leaks, dependency problems or malicious presets privately through GitHub's **Security > Report a vulnerability** if private reporting is enabled. If it is not enabled, ask the maintainer for a private contact using a non-sensitive issue. Do not post exploit details or private data publicly. Include version, Windows build, minimal reproduction and impact. Do not include credentials, recorded input, complete device paths or secrets.

Stop using the engine if input behavior is unsafe. Ctrl+Alt+F12 requests emergency stop; it cannot guarantee interrupting a blocked kernel call. The project does not require disabling security protections. Macros can change other applications or launch local software; inspect any shared macro before assigning it. Cancelling cannot reverse actions already taken. No auto-download of scripts or drivers is implemented. Persistent diagnostics use fixed event categories; exports are voluntary, local and should be reviewed before sharing.
