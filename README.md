# AetherPhysics
Local-first, CPU classical mechanics laboratory under development.

**Development branch — not a qualified v1.0 release.** Initial supported runtime: planar point mechanics, fixed-step solvers, sealed small-run records. The project schema includes rigid geometry, but rigid simulation is not yet enabled.

## Developer quick start
Python 3.11 or 3.12:

    python -m venv .venv
    # Activate the virtual environment for your shell
    python -m pip install -e ".[test]"
    aetherphysics doctor --json
    aetherphysics validate examples/spring.aphys.json
    aetherphysics run examples/spring.aphys.json --out runs
    python -m pytest -q

Use the returned run directory with `aetherphysics analyze RUN_DIR --metric energy`.
Coordinates: x right, y up, SI unless explicitly dimensionless. Verlet rejects velocity-dependent forces. Explicit Euler is a first-order teaching method, not energy conserving.

See [normative handoff](docs/AetherPhysics-Master-Implementation-Handoff.md) and [gate ledger](docs/evidence/gates.json). No license for application code has been assigned by the owner. Dependency ranges are not release locks.
