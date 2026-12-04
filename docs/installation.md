# Installation and removal

AetherPhysics is a local CPU application for x86-64 Python 3.11 or 3.12. The
initial platform targets are Windows 10/11 and Ubuntu 22.04/24.04.
The evidence ledger, not this target list, establishes verified platforms.

Windows: install Python and make its executable available on PATH, then run
`powershell -ExecutionPolicy Bypass -File .\install.ps1`. On Ubuntu install
Python and the matching venv package. For the desktop install OS libraries
libegl1, libgl1, libxkbcommon0, libdbus-1-3, libxcb-cursor0, libfontconfig1,
libxrender1 and libxext6 using your system package manager. Run
`bash install.sh`. Neither application installer elevates privileges.

Install FFmpeg and ffprobe separately from a trusted local distribution, on
PATH (or use explicit executable paths in CLI video export). Qt is raster
rendered; no GPU or Blender is required.

Use `--base` (Ubuntu) or `-Base` (PowerShell) for headless numerical use.
Full installations include development verification tools so the acceptance
suite can be rerun. Installer exits if a verified lock is missing. To prepare
an offline wheelhouse on a matching connected host, run
`python -m pip download --only-binary=:all: --require-hashes -r requirements/<platform-lock>.txt -d wheelhouse`.
Copy the wheelhouse and repository together. Use `bash install.sh --offline wheelhouse`
or `.\install.ps1 -Offline wheelhouse`. The app builds from local source
without contacting a package index. Native system packages must already be present.

Run `./aether.sh doctor --json` or `.\aether.ps1 doctor --json`.
Launch GUI with the same wrapper plus `gui`. Remove the project-local
.venv directory to uninstall; preserve your separately stored experiments
and sealed runs. No global installation, account, or background service is required.

For native Linux XCB startup, ensure the Qt XCB runtime libraries (including libxkbcommon-x11-0 and libxcb-cursor0) are installed. Run the finite startup check with the platform wrapper: `./aether.sh gui --smoke` or `.\\aether.ps1 gui --smoke`. Native machine evidence and actual human review are documented in [native desktop acceptance](native-desktop-acceptance.md).
