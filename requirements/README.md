# Platform locks
Maintainers resolve on the supported x86-64 platform and Python minor version using
`python requirements/resolve.py --out resolved`. Only binary wheels are permitted.
The resulting lock and inventory must be independently reviewed and committed before the installer
accepts that platform. For offline installation, supply a wheelhouse containing the exact hashed
wheels; pip is run with --no-index and --require-hashes. The application is built locally from
the checked-out source without build isolation or dependency resolution. No runtime network
access is needed. Native Qt libraries and FFmpeg are OS-level prerequisites, not Python wheels.
The inventory records wheel metadata, not a legal determination of license compliance.
