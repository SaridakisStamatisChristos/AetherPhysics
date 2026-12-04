<div align="center">

<img src="docs/images/physics-laboratory.svg" alt="AetherPhysics scientific illustration: ideal projectile motion, harmonic oscillator phase portrait and Keplerian ellipse" width="100%">

# AetherPhysics

**A local-first scientific workstation for planar classical mechanics.**

*Build physical systems · simulate motion · inspect numerical evidence · reproduce experiments*

[![Release matrix](https://github.com/SaridakisStamatisChristos/AetherPhysics/actions/workflows/release.yml/badge.svg)](https://github.com/SaridakisStamatisChristos/AetherPhysics/actions/workflows/release.yml)
[![Source quality](https://github.com/SaridakisStamatisChristos/AetherPhysics/actions/workflows/quality-diagnostics.yml/badge.svg)](https://github.com/SaridakisStamatisChristos/AetherPhysics/actions/workflows/quality-diagnostics.yml)
![Python](https://img.shields.io/badge/Python-3.11%20%7C%203.12-3776AB)
![Execution](https://img.shields.io/badge/Execution-local%20CPU-147D82)
[![License](https://img.shields.io/badge/License-Apache%202.0-blue.svg)](LICENSE)

[Quick start](#quick-start) · [Laboratory gallery](#laboratory-gallery) · [Architecture](#architecture) · [Scientific scope](#scientific-scope) · [Verification](#verification)

</div>

> The banner contains analytic illustrations, not screenshots or measured simulation output.

## Overview

AetherPhysics combines a native Qt scene editor, deterministic point mechanics,
adaptive SciPy integration, Pymunk rigid-body contacts, guided experiments,
replay and measurement, and local scientific exports. It is designed for
students, educators, researchers and developers exploring classical mechanics
without an account, paid API, mandatory GPU or Blender.

| Laboratory | Explore |
| --- | --- |
| Point mechanics | Gravity, drag, springs, driven motion, projectile trajectories |
| Oscillators | Period, damping, coupled systems and smooth phase comparison |
| Orbital mechanics | Mutual gravity, binary and elliptic systems, three-body motion |
| Rigid-body dynamics | Planar bodies, impulses, friction, restitution and constraints |
| Scientific studio | Typed editing, linked traces, time scrubbing, replay, comparison |
| Experiment automation | Scalar and Cartesian sweeps, Python SDK and CLI |
| Reproducible exchange | Sealed runs, provenance, recoverable journals and checksummed bundles |
| Scientific publishing | SVG/PNG plates, CSV data and FFmpeg MP4 output |

## Architecture

```mermaid
flowchart LR
  P[Typed project] --> C[Validated compiler]
  C --> N[NumPy point integrators]
  C --> S[SciPy adaptive]
  C --> R[Pymunk rigid2d]
  N --> T[Immutable trajectory]
  S --> T
  R --> T
  T --> A[Analysis and sweeps]
  T --> G[Qt studio and replay]
  T --> E[SVG PNG MP4 data]
  T --> B[Checksummed exchange bundle]
```

## Quick start

Clone the repository and install Python 3.11 or 3.12. On Windows (PowerShell):

```powershell
git clone https://github.com/SaridakisStamatisChristos/AetherPhysics.git
cd AetherPhysics
powershell -ExecutionPolicy Bypass -File .\install.ps1
.\aether.ps1 doctor --json
.\aether.ps1 gui
```

On Ubuntu:

```bash
git clone https://github.com/SaridakisStamatisChristos/AetherPhysics.git
cd AetherPhysics
bash install.sh
./aether.sh doctor --json
./aether.sh gui
```

Install native Qt libraries and FFmpeg separately as described in
[installation and offline setup](docs/installation.md). Use the platform wrapper
or activate the local virtual environment for the CLI examples below. The hashed
platform installer is authoritative; developer installs with pip may resolve
newer dependency versions and are not release-reproducible.

```bash
aetherphysics doctor --json
aetherphysics examples list
aetherphysics examples copy spring --out spring.json
aetherphysics validate spring.json
aetherphysics run spring.json --out runs --json
aetherphysics gui spring.json
```

Use the run directory returned by the run command in the following commands
(replace RUN_DIR with its actual path).

```bash
aetherphysics analyze RUN_DIR --metric energy
aetherphysics export RUN_DIR --format svg --view scene --out scene.svg
aetherphysics export RUN_DIR --format png --view energy --out energy.png
aetherphysics export RUN_DIR --format mp4 --out motion.mp4
aetherphysics export RUN_DIR --format csv --out data.csv
aetherphysics bundle RUN_DIR --out experiment.aetherbundle
aetherphysics import experiment.aetherbundle
aetherphysics compare RUN_DIR RUN_DIR
aetherphysics sweep spring.json --parameter forces.s1.k --values 1,4,9 --out sweeps
```

## Laboratory gallery

The installed catalogue includes spring, coupled and damped oscillators,
driven motion, pendulum, free fall, projectile with and without drag, binary
and elliptic orbits, three-body motion, collision, billiards, incline, sliding friction, two-link pendulum,
Newton's cradle and stack. Each is editable as a typed scene rather than a hard-coded animation.
Use the gallery in the desktop or `examples copy` in the CLI.

### From model to evidence

```mermaid
flowchart LR
  A[Choose experiment] --> B[Edit typed scene]
  B --> C[Validate and solve]
  C --> D[Inspect trace and replay]
  D --> E[Compare or sweep]
  E --> F[Seal and export]
  D --> B
```

See the [guided tutorial](docs/tutorial.md) and [18 independent laboratory predicates](docs/lab-oracles.md).

## Recovery and grid experiments

Output-directory simulations write recoverable checkpoints as they run. After an interrupted process has stopped, use `aetherphysics recover RUN_JOURNAL --out recovered`. The recovered result is explicitly FAILED. Use `aetherphysics sweep-grid spring.json --grid '{"forces.s1.k":[1,4,9],"bodies.m1.mass":[1,2]}' --out sweeps` for bounded Cartesian experiments. See [guided tutorial](docs/tutorial.md).

## Python SDK

```python
from aetherphysics import load_project, simulate, analyze, export
from aetherphysics.storage import seal

project = load_project("spring.json")
run = simulate(project)
print(run.status, analyze(run, ["energy", "period"]))
path = seal(run, "runs")
export(run, "svg", "spring.svg")
```

## Scientific scope

The point backend uses fixed tick Euler, semi-implicit Euler, velocity
Verlet and RK4, plus bounded RK45/DOP853 segments. Rigid contact is a separate
native-engine approximation, not an exact simultaneous-impact solver.
Unsupported metrics are identified rather than silently treated as physical
measurements. All output is simulated data, not experimental measurements.
Read [science](docs/science.md), [contact model](docs/contact-model.md),
[artifact formats](docs/formats.md) and [dependency provenance](THIRD_PARTY_NOTICES.md).

No paid APIs, cloud runtime, Blender or mandatory GPU. The repository remains a development candidate until the mandatory release evidence is complete, even after integration into main. Do not equate
offscreen Qt CI with hands-on desktop acceptance.

## Dependency provenance

See [dependency evidence](docs/dependencies.md) and [the committed project schema](schemas/project-v1.json).

## Verification

The [acceptance ledger](docs/evidence/gates.json) records 24/30 verified gates at
the last documented checkpoint; E1–E5 and F5 remain partial. Campaigns A–F
constitute the initial implementation scope; G–L remain reserved.
The [master handoff](docs/AetherPhysics-Master-Implementation-Handoff.md)
defines the contracts, and the [residual closure report](docs/evidence/residual-closure-2026-12-04.md)
records the exact evidence and revisions.

Historical hosted measurements (not physical reference-machine results):

| Workload | Observed | Target |
| --- | ---: | ---: |
| Sealed 100k-sample Studio plot/seek/render, descriptive p95 | 122.867 ms | ≤250 ms |
| Desktop replay frame, descriptive p95 | 18.094 ms | ≤50 ms |

[Hosted assurance run](https://github.com/SaridakisStamatisChristos/AetherPhysics/actions/runs/47327452026) at `5ba6335b`.
These measurements are not generalized to other hardware.

**Deferred acceptance:** final full-size visual re-review, logged-in physical
Windows/Ubuntu interaction, accessibility/action counts, and specified
reference-host timing. See [native desktop acceptance](docs/native-desktop-acceptance.md).
Integration into main is not a certification or version tag.


Run the test suite from the installed environment using `python -m pytest -q`.
The Actions workflows record actual checks; consult the campaign checkpoint for
unverified gates, performance measurements and remaining work.

## Scientific acceptance and audit

The [independent lab predicates](docs/lab-oracles.md) explain all 18 example checks. [SOTA audit and remediation ledger](docs/evidence/sota-audit-2026-12-04.md) records the defects found after the first green matrix. The SDK exposes `compare_phase` for smooth sinusoidal point trajectories and rejects unsupported contact or poorly resolved fits. Provenance attached to a run describes the original producer, not the machine that later imports or exports it. Native desktop acceptance is separate from automated Qt rendering.

## License

AetherPhysics is licensed under the [Apache License, Version 2.0](LICENSE).
Third-party dependencies remain subject to their own licenses and obligations;
see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). In particular, the
application license does not replace Qt or FFmpeg licensing requirements.
