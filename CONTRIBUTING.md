# Contributing

Start with a reproducible issue or propose a small change. Until the source license is adopted, do not submit code you do not have permission to share. After maintainer approval, contributions should be under the chosen project license; third-party material must be clearly identified and licensed.

1. Fork and create a feature branch. Use Python 3.12 and a virtual environment; install `requirements.txt` on Windows.
2. Run `python -m unittest discover -s tests -q`. Add regression tests for behavior changes. Use mocks for native calls. Never run driver installation in CI.
3. Keep device identity checks, bounded queues, explicit permissions, cancellation and filter cleanup intact. No global input-remapping fallback, arbitrary HID writes or forced driver installation.
4. Explain changes, test results, Windows version and receiver mode. Do not include private profiles, captures, executable builds or third-party binaries. Follow SECURITY.md for sensitive flaws.
5. Submit a PR and wait for review. Hardware-specific claims need explicit manual tests; screenshots must be your own and redacted.

For macros, follow the gallery format, keep actions small, and avoid destructive actions, scripts, personal data, credential entry or gaming-abuse automation. Never hide side effects.
