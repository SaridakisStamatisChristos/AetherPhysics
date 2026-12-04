# AetherPhysics — Master Implementation Handoff

**Version:** 1.0 specification • 3 December 2026  
**Program:** Aether scientific ecosystem, wave II, project 1 of 7  
**Target:** https://github.com/SaridakisStamatisChristos/AetherPhysics  
**Scope:** A1–F5 initial release; G1–L5 advanced releases; 60 independently accountable subcampaigns.  
**Status:** implementation specification, not implementation or certification. All performance figures are targets, not measured results.  
**Execution doctrine:** core code first; local-first, CPU-capable, deterministic where supported, evidence-gated delivery.

## 0. Executive directive and definition of success

Build a desktop laboratory for classical mechanics that lets someone construct a physical experiment, inspect the governing equations, run and replay a simulation, measure its behavior, independently assess its numerical quality, and publish attractive diagrams, data and videos without a remote account or GPU. It must be useful to a teacher making a demonstration, a student investigating a model, a developer exploring numerical methods, and a researcher generating reproducible exploratory results. The product is neither a game engine with a few physical overlays nor an unrestricted engineering certification package. Its defining value is the combination of understandable physics, editability, trustworthy numerical instrumentation and polished scientific media.

A–F is a deliberately planar-first vertical slice: point mechanics, oscillator systems, small N-body gravity systems in a plane, rigid circles and convex bodies with contacts and elementary constraints, a GUI, experiment comparison, data exports and video production. Three-dimensional articulated mechanisms and research solvers belong to G–L. A simple project must be runnable from the SDK, CLI and GUI with identical scientific configuration and output semantics. Use a single application process with a cancellable simulation worker, not a local web service farm. The initial workflow must not need authentication, database servers, Docker, Blender, AI-generated graphics, internet access after installation or proprietary numerical software.

A two-day sprint is an ambitious development constraint, not a reason to waive acceptance tests or a promise of completion. The sprint is successful when A–F functionality is evidenced, not when a branch contains thirty named folders. If a capability is incomplete, report its ID, blocker and reproducer; never substitute an inert button, sample-only hardcoding, mislabeled approximation or fake green check. Future features are absent from the initial UI unless their capability is actually available. G–L requirements are fully normative for their respective future campaigns but not initial release blockers.

### 0.1 Product boundaries

- AetherPhysics owns classical mechanical state, forces, constraints, contact dynamics, experimental measurement, and the visualization of these quantities. It does not own general electrical network simulation, full astronomical ephemerides, optical wave propagation, general CFD, quantum state evolution, or controller synthesis. AetherCircuit, AetherCosmos, AetherOptics, AetherFluid, AetherQuantum and AetherControl own those respective domains. The physics laboratory may import their results and exchange mechanical boundary data.
- Scientific point dynamics and engine-based contact mechanics have different fidelity contracts. Users must see the active backend and its approximation limits. Do not silently use a collision engine to integrate an analytical benchmark or claim that a compliant contact is an exact rigid impact.
- No medical, aerospace, safety-critical, industrial certification or design-assurance claims. No numerical simulation is physical validation without measured data and uncertainty. All default experiments are idealized models with known assumptions.
- Source and output remain local. Dependency retrieval is allowed during explicit install, not during ordinary use. Offline installation uses a prepared wheelhouse and locally supplied encoder. No telemetry or remote fonts.

### 0.2 Requirements ledger and assumptions

The following umbrella requirements are hard unless marked SHOULD. Each subcampaign later has its own ID and executable gate; the implementation must record an umbrella-to-subcampaign and test mapping in `docs/evidence/requirements.json`.

| Requirement | Acceptance evidence | Owners |
|---|---|---|
| R01 Validated typed SI scene and stable project schema | JSON Schema, invalid-input and round-trip tests | A1–A3 |
| R02 Physically consistent point dynamics and integrators | Closed-form and convergence tests | A4–B5 |
| R03 Real collisions, rotations and joints | Impulse, rest, contact and timestep-refinement fixtures | C1–C5 |
| R04 Gravity and experiment analysis | Kepler/COM oracles, reproducible sweep and metrics | D1–D5 |
| R05 Interactive accessible scientific desktop | Actual Windows/Ubuntu startup and interaction evidence | E1–E5 |
| R06 Complete data, PNG, SVG and MP4 outputs | Parsed exports, decoder/ffprobe checks, visual review | F1–F3 |
| R07 CLI, SDK, installation, docs, CI | Clean-environment natural-command tests | A5, F4–F5 |
| R08 Local-first, CPU and fail-safe resource limits | Network-denied runtime tests, memory and cancellation fixtures | A–F |
| R09 Provenance, reproducibility and independent review | Manifest hashes, analytic/differential checks, exact-head CI | A–F |
| R10 Interoperability without hard coupling | Versioned fixture bundles, adapter capability checks | F4, K1–K5 |
| R11 Advanced capability contracts | G1–L5 evidence only when promoted | G–L |
| R12 Performance and visual excellence (SHOULD) | Named hardware, raw benchmark samples, reviewed renders | E–F, L |

Assumptions selected for this specification: A-01 desktop Python 3.11/3.12 on x86-64 Windows 10/11 and Ubuntu 22.04/24.04 where the locked libraries support them; no claim for ARM or macOS until tested. A-02 the application license is owner-selected; no incompatible code may be imported before that choice. A-03 PySide6 and Pymunk wheels are available for the tested matrix; the implementer must resolve and verify the actual versions. A-04 sibling project interfaces have not been contract-verified; interop below is a proposed exchange contract with independently valid fixtures, not a claim that existing repos already implement it. A-05 default units are SI with optional display units and explicitly dimensionless scenarios. A-06 full A–F is optimized for modest systems, not millions of interacting objects. A-07 deterministic replay means same configuration, pinned environment and stable execution order, not universal bitwise equality across processors. Invalidate these assumptions on contrary repository, wheel, licensing or scientific evidence and write an ADR rather than quietly changing the specification.

## 1. Existing software, reuse strategy and provenance

Choose mature libraries for sophisticated integration, contact solving, plotting and video encoding; keep our own code concentrated on orchestration, experiment semantics, transparent reference mechanics, validation, scene editing and scientific visualization. No fork of a large engine merely to relabel it. Prefer adapter composition so numerical tests are not coupled to GUI or native-engine internals.

| Component | Role and decision | License / caveat |
|---|---|---|
| NumPy | Required array storage, vector algebra, linear algebra and reference kernels. | BSD-3-Clause; inspect bundled numerical runtime notices. |
| SciPy | Required `solve_ivp`, roots, eigensystems and later optimization/statistics. DOP853 is a high-accuracy nonstiff comparator; Radau/BDF later for stiff cases. | BSD-3-Clause; local tolerances are not global error guarantees. |
| Pymunk | Required A–F contact/joint adapter. The current upstream describes a Munk2D fork of Chipmunk2D; do not assume all versions use the identical native library. | MIT upstream; pin and inspect native dependencies and platform wheels. |
| PySide6 + Qt | Desktop docking, scene editing, painting, keyboard navigation, dialogs. Use raster QPainter/QGraphicsView for the initial product. | LGPLv3/GPLv3 or commercial; use appropriate LGPL modules dynamically, retain notices and replacement rights where applicable. |
| PyQtGraph | Fast linked live plots and selection; use plot decimation only for presentation. | MIT; no mandatory OpenGL paths. |
| Matplotlib | Agg headless charts, SVG, reproducible figures; optional mathtext labels. | Matplotlib license based on PSF; verify fonts and bundled assets. |
| Pydantic or dataclasses + jsonschema | Validate structured input, generate/maintain public schema. Choose one model authority, not parallel divergent models. | Pydantic MIT, jsonschema MIT; confirm resolved releases. |
| FFmpeg/ffprobe | External subprocess for CPU encoding and export validation; user-supplied path or locally prepared installation. | Build-dependent LGPL/GPL and codec obligations; do not redistribute an unknown executable. |
| SymPy | G–I symbolic mechanics and derivative/equation generation for trusted models. | BSD-style; never parse arbitrary untrusted text with evaluation enabled. |
| MuJoCo | G candidate for 3D articulated CPU dynamics, constraints and instrumentation. Use official Python API and disable renderer by default in compute workers. | Apache-2.0; exact model/solver configuration is part of evidence. |
| REBOUND | H candidate for long-term gravitational benchmarks and optional integrators. | GPL-family upstream; inspect exact version and intended distribution; no hard initial dependency. Prefer analytic/independent references even without it. |
| Project Chrono | Alternative later multibody/compliant-contact backend, not a second mandatory engine. | BSD-3-Clause upstream; build and wheel costs justify deferral. |
| PhET / Tracker / Algodoo | UX and pedagogical references: guided labs, apparatus view, motion tracking, approachable controls. | Do not copy branded content or assets. Current regular PhET HTML simulations have CC BY-NC terms; legacy terms differ. Tracker/Algodoo licensing and reuse must be evaluated separately. |

Alternatives rejected for initial release: full custom 2D/3D contact solver (contact robustness and joint convergence dominate sprint); a universal ODE engine for everything (rigid impacts are nonsmooth); Unity/Unreal or Blender (workflow and deployment burden); browser UI plus server/IPC stack (more build, security and deterministic-export surfaces for little initial benefit); GPU-first physics (contradicts CPU base). A one-backend design using MuJoCo for all initial mechanics would reduce adapters but conceal the simple equations and complicate planar science; retain two explicitly distinct domains instead. The Python numerical kernel is intentionally small, not a reinvention of SciPy.

Sources consulted 3 December 2026, with primary documentation as the intended source of truth. No dependency versions or current platform wheels have been installed or certified in this specification session. The implementation must record actual versions, hashes, upstream revision where relevant, selected extras, SPDX identifiers and license text.

- [SciPy solve_ivp reference](https://docs.scipy.org/doc/scipy/reference/generated/scipy.integrate.solve_ivp.html): solver families, events, dense output and tolerances.
- [Pymunk upstream](https://www.pymunk.org/en/latest/) and [API](https://www.pymunk.org/en/latest/pymunk.html): bodies, shapes, joints, contact arbiters.
- [Qt for Python](https://doc.qt.io/qtforpython-6/), [licensing](https://doc.qt.io/qtforpython-6/licenses.html) and [Qt module licensing](https://doc.qt.io/qt-6/licensing.html).
- [PyQtGraph](https://www.pyqtgraph.org/), [Matplotlib licensing](https://matplotlib.org/stable/project/license.html), [FFmpeg legal information](https://ffmpeg.org/legal.html).
- [MuJoCo Python API](https://mujoco.readthedocs.io/en/stable/python.html), [Project Chrono upstream](https://github.com/projectchrono/chrono), [SymPy license](https://github.com/sympy/sympy/blob/master/LICENSE).
- [PhET licensing](https://phet.colorado.edu/en/licensing) and [REBOUND project](https://github.com/hannorein/rebound) for implementation-time legal and technical verification. The latter is a candidate reference, not a dependency commitment.

Maintain `THIRD_PARTY_NOTICES.md`, `docs/dependencies.md`, dependency inventory with URLs/versions/checksums/licenses, and an SPDX or CycloneDX SBOM for each distributed bundle. Separate application code, wheelhouse, optional external executables and original example artwork. Preserve attribution when porting code; do not use undocumented snippets from sibling repos. Do not declare a license for user-owned code without authority. If owner has not chosen one, do not claim the application is open-source or redistribute it as such; continue local development using lawful dependencies.

## 2. Architecture, ownership and repository layout

```
              GUI / CLI / Python SDK
                       |
        typed commands / project services
                       |
   SceneSpec -> validate -> compile -> RunConfig
                              |
       +----------------------+----------------------+
       |                                             |
 PointBackend (NumPy / SciPy)                Rigid2DBackend (Pymunk)
       |                                             |
       +----------- RunRecord / events --------------+
                              |
                 analysis / comparison / probes
                              |
             renderer / replay / export / adapters
```

The editable scene is declarative; compile into a private runtime representation once per run. `RunRecord` is immutable after finalization. A worker owns every mutable solver array and engine instance; GUI reads immutable snapshots via queued signals and does not step physics directly. The time series is streamed into an append-only staging folder, finalized with atomic manifest commit. The controller handles state transitions and requests; exporters read a sealed record, not a live engine. A plot selection never changes physical state. Changing gravity, friction or model parameters while viewing a run creates a new revision and run, not retrospective mutation. Interactive impulses during a run are permitted only as explicit tick-scheduled commands, recorded in the event stream; defer interactive force injection until E2 if that path is tested.

```
AetherPhysics/
  README.md                 # quick start, gallery, actual commands, scope and limits
  AGENTS.md / CLAUDE.md     # full contents in appendix
  pyproject.toml            # entry points, extras, tool settings
  requirements/             # platform-specific hashed lock sets, wheelhouse manifest
  install.ps1 / install.sh  # create .venv, verify locks, install and doctor
  aether.ps1 / aether.sh    # venv-aware CLI wrappers, propagate exit status
  THIRD_PARTY_NOTICES.md
  src/aetherphysics/
    __init__.py / __main__.py
    contracts/              # scene, solver settings, result, event, units, errors
    core/                   # compiler, force registry, state vectors, run loop
    mechanics/              # point forces, oscillators, gravity, analytic references
    solvers/                # fixed-step, adaptive wrapper, backend protocols
    backends/               # point.py, rigid2d.py; G+ optional separate adapters
    analysis/               # metrics, probes, convergence, sweeps
    storage/                # schema, migration, manifests, trajectory chunks
    render/                 # scene primitives, palettes, camera, plot templates
    exports/                # csv, npz, svg, png, ffmpeg, bundles
    app/                    # controller, lifecycle, worker, command history
    ui/                     # window, canvas, inspector, plots, timeline, dialogs
    interop/                # stable fixture exchange, capability registry
    cli.py / sdk.py         # same application layer, no GUI import in core path
  schemas/                 # project, run, bundle, capability, metric JSON Schema
  examples/                # original scenes, experiment metadata, expected oracle
  tests/
    unit/                   # contracts and pure numerical kernels
    scientific/             # independent analytic, manufactured, differential oracles
    adversarial/            # hostile files, pathological numerical inputs, cancellation
    integration/            # SDK, CLI, export, storage, sibling fixture contracts
    ui/                     # offscreen interaction and real desktop smoke procedures
    regression/             # minimized bugs, fixed seeds and known failures
    fixtures/               # hand-authored small data, tolerances, attribution
  benchmarks/               # reproducible workload scripts and raw-data schema
  docs/
    architecture.md / science.md / formats.md / limitations.md
    tutorial.md / dependencies.md / release-checklist.md
    adr/                    # decisions, rejected alternatives, scope changes
    evidence/               # requirements, gates, claims, verification, handoff state
  .github/workflows/        # scoped verification, full release matrix
```

Python package imports are one-directional: contracts and low-level math do not import the controller, Qt, Pymunk or filesystem. Storage depends on contracts; backend adapters may import their third-party libraries; app composes them; UI/CLI are clients. SDK must expose headless operation even when GUI extras are absent. An optional backend's import failure becomes a typed availability diagnostic, not a failure of base package import. Keep file count sensible; combine small cohesive modules rather than mechanically creating empty directories for future work.

### 2.1 Lifecycle and resource policy

Run states: `CREATED -> VALIDATED -> RUNNING -> COMPLETED | CANCELLED | FAILED`, with `PAUSED` between running intervals for fixed-step backends. Adaptive solves may cancel only at bounded segment boundaries; expose this limitation and disable instant pause if unsupported. `INVALID` applies before execution. Partial data may be explicitly exported with status and actual end time; not advertised as completed. Cancel requests are cooperative, checked each fixed tick or bounded adaptive segment and each export frame. On close, request cancellation and join worker; do not destroy a running native engine from UI thread. Large sweeps later use subprocess isolation and bounded concurrency. No infinite retries.

Use stable IDs, sorted insertion order, float64 states, fixed seeds from `numpy.random.Generator(PCG64)` and single-thread solver settings for reproducibility fixtures. Record BLAS/library/backend versions, thread counts, platform, CPU architecture, random seed, command log, solver step/accuracy settings, schema, source commit where available, initial state hash and termination reason. Different platforms compare with explicit tolerances, not exact byte identity. Render timing and scientific time are distinct. Bound user inputs: baseline max 2,000 bodies in rigid scenes, default warning above 250; point direct gravity max 2,000 unless explicit resource override; max 1e7 fixed steps and 2 GiB planned output by default, 64 MiB input project limit, default 10,000 saved frames. Before execution estimate samples × bodies × fields × 8 bytes plus overhead; reject limits with a remedy. Enforce allocation checks, chunked output and actual disk-space reserve. Bounds are operational defaults, not accuracy recommendations.

## 3. Mathematical specification and numerical contracts

### 3.1 Coordinate and state model

Use right-handed Cartesian coordinates, x right, y up, z out of planar viewport, positive planar angle counterclockwise, radians internally. World coordinates do not depend on pixels. Screen conversion is `px = ox + s*x`, `py = oy - s*y`. Time in seconds; mass kg; force N; torque N·m; energy J; angular velocity rad/s; inertia kg·m². Gravitational acceleration default `(0,-9.80665)` m/s² for terrestrial examples, explicitly editable and disabled in isolated space examples. Store state at tick zero. For planar point masses `q,v ∈ R^(N×2)`, `m_i>0`; rigid bodies additionally have `theta,omega`, center-of-mass transform and positive inertia. Static and kinematic bodies are explicitly tagged, never represented by infinite JSON mass. Kinematic prescribed motion is an external work source. Shapes use body-local vertices about a declared center of mass. Unit scale factors must be positive, finite, and reversible within stated numerical tolerance. Do not compare quantities with mismatched dimensions.

The ordinary differential equations are `dq/dt=v`, `dv/dt=F(q,v,t)/m`; for planar rotation `dθ/dt=ω`, `I dω/dt=τ`. Net force evaluation is pure and must not mutate supplied arrays. Force composition sums each registered contribution once; pair interactions are evaluated once per unordered pair where equal-and-opposite updates are required. Track external versus internal force tags, force at center vs point of application and torque `r_x F_y - r_y F_x`. Reject force models incompatible with the backend instead of ignoring them. Dynamic body mass/inertia finite positive; coefficient of restitution in [0,1], friction nonnegative finite, zero-size geometry invalid. Reject NaN, infinity, overflow-producing configuration, zero-length normals and degenerate convex polygons with actionable errors.

### 3.2 Forces, analytic cases and integrators

Uniform gravity `F=mg`; potential `U=-m g·q` relative to the origin. Linear drag `F=-c v` (`c>=0`, kg/s), quadratic drag `F=-b |v| v` (`b>=0`, kg/m); document reference fluid as stationary. Hooke spring between endpoints: `d=q_j-q_i`, `l=|d|`, `n=d/l`, `F_i=[k(l-l0)+c (v_j-v_i)·n]n`, `F_j=-F_i`; `U=0.5 k(l-l0)^2`. If coincident endpoints with nonzero rest length or axial damping direction undefined, reject/terminate with typed singularity rather than invent a direction. A zero-rest undamped spring can use `k*d` at zero separation. Constant external force can be paired with potential or recorded as work, never both. Single oscillator `m x''+c x'+kx=f(t)` has `ω0=sqrt(k/m)`, damping ratio `ζ=c/(2 sqrt(km))`; exact free undamped solution, exponential underdamped envelope, critical and overdamped branches, sinusoidal forcing and resonance with finite-time response.

Supported fixed methods:

- Explicit Euler: `q'=q+h v`, `v'=v+h a(q,v,t)`, order 1; deliberately offered as a teaching baseline with energy-growth warning.
- Semi-implicit Euler: kick then drift, `v'=v+h a`, `q'=q+h v'`; first-order; symplectic only for appropriate conservative separable Hamiltonian forces, not arbitrary damping.
- Velocity Verlet: `v_half=v+h a(q,t)/2`, `q'=q+h v_half`, `v'=v_half+h a(q',t+h)/2`; second order for smooth position-dependent accelerations; restrict to velocity-independent forces. Do not feed linear drag into this formulation and claim second-order accuracy.
- Classical RK4: four evaluations of first-order coupled `y=(q,v)`, standard weights 1,2,2,1 over 6; fourth order for smooth ODEs; no universal conservation claim.
- SciPy adaptive RK45/DOP853: explicit absolute/relative tolerances, per-component scaling where state mixes dimensions, max_step, solver success check; dense evaluation only inside solved interval. For stiff cases initial release warns/recommends later Radau/BDF, not a silent fallback. Event root detection can miss multiple crossings per step; bracket analytical event fixtures and set max_step appropriately.

For fixed run duration require integer `n_steps` or an exactly specified conversion from duration and `dt` with tolerance; reject nonintegral final tick rather than silently shortening or introducing a variable last step. Output interval is integer sample stride; always include final state even if not stride-aligned. Adaptive sample time uses an explicit monotone grid including endpoints and events separately. Error norms: `abs(a-b) <= atol + rtol*abs(b)` componentwise; global error reference explicitly dimensioned or normalized by chosen scale. For convergence use h, h/2, h/4 on a smooth nondegenerate interval, `p=log2(E_h/E_h/2)` only when both errors are above roundoff floor and event discontinuities absent. Local adaptive tolerance is not promised global accuracy. For conservative systems track drift normalized by `max(|E0|, kinetic_scale+potential_scale, declared E_floor)`; no division by zero or arbitrary unreported rescaling.

### 3.3 Impact and contact mechanics

For an isolated smooth contact with normal n from A to B, contact-point relative velocity `vrel=(vB+ωB×rB)-(vA+ωA×rA)`; closing when `vrel·n<0`. Normal impulse magnitude `j=-(1+e)(vrel·n)/(inv_mA+inv_mB+(rA×n)^2 inv_IA+(rB×n)^2 inv_IB)`. Apply `-j n` to A and `+j n` to B; torques from contact offsets. No impulse on separating pairs, no solve with zero denominator. Friction tangent impulse bounded by Coulomb cone in 2D `|jt|<=μ jn`; sticking vs sliding depends on required impulse. This formula is an independent single-contact oracle, not a prescription to replace Pymunk's iterative solver for coupled contacts. For equal head-on masses and e=1 exchange velocities; e=0 removes relative normal speed; oblique frictionless tangential component preserved. Inelastic kinetic loss for point normal collision is `0.5*m_reduced*(1-e^2)*vn^2`. Angular momentum is about an explicitly defined reference origin.

Pymunk dynamic/static/kinematic mapping, circle, segment and convex poly shape, shape-derived moment where applicable, explicit material combining rule: choose product (`eA*eB`, `μA*μB`) or override callbacks to enforce a documented alternative; tests configure pair values to achieve intended effective coefficient. Use fixed `dt=1/240` default and deterministic single-thread space construction, pinned iterations (e.g. 20), damping 1.0 unless explicitly configured, sleeping disabled for deterministic science fixtures. Expose slop/bias and penetration diagnostics. Contacts are approximate; do not claim exact preservation in stacked bodies. High-speed discrete collisions can tunnel. Implement a conservative supported-scene displacement guard: estimate maximum relative translational plus rotational sweep per tick compared with smallest supported contact feature thickness/radius, warn or reject when exceeding declared ratio (e.g. 0.25), include acceleration allowance; this is a heuristic, not general CCD proof. Zero-thickness segments use explicit positive collision radius in guarded examples. Do not silently reduce dt; deterministic user-approved substepping in G. Persistent impulses are step quantities, not continuous forces; display mean force as impulse/dt only with averaging label. Backend constraint impulses are diagnostics, not exact joint reactions absent calibration. Resting contact, static friction and joint drift are measured with solver settings in metadata.

### 3.4 Gravity, invariants and singularities

For mutually interacting positive masses, softened pair force `F_i=G m_i m_j (q_j-q_i)/(r²+ε²)^(3/2)` and pair potential `-G m_i m_j/sqrt(r²+ε²)`. `G=6.67430e-11 m³ kg⁻¹ s⁻²` default, allow scaled dimensionless systems with explicit metadata. The softening parameter is nonnegative, changes the force law and must be recorded; Kepler analytic tests use ε=0, no close approach. At ε=0 and zero separation fail with `SINGULARITY`; on crossing configured minimum separation terminate or warn according to specified policy; do not silently merge masses. Compute pair forces in blocks with O(N²) work and O(N+B²) temporary space where B is tile size; reference small-system pair loop independent of optimized kernel. For 2-body relative orbit `μ=G(m1+m2)`, circular speed `sqrt(μ/r)`, period `2π sqrt(r³/μ)`; barycentric positions and velocities preserve COM. For bound ellipse `a=-μ/(2 ε_specific)`, `e_vec=(v×h)/μ-r/|r|` using embedded 3D vectors, `T=2π sqrt(a³/μ)`. Derive angular momentum and energy diagnostics for unsoftened isolated model only. Softened potential diagnostics must match the softened force, not Kepler. Conservation may be expected only for closed conservative systems, with explicit numerical residual rather than exact equality.

### 3.5 Measurement and energy accounting

Record `K_trans=Σ 1/2 m|v|²`, `K_rot=Σ 1/2 Iω²`, known potentials, total mechanical energy, momentum, angular momentum, COM, net force and relevant constraint residuals. Use stable summation when necessary. Work of external time-dependent/nonconservative forces via consistent quadrature; drag dissipation via integral of `-F_drag·v`; impact loss through event or measured kinetic discontinuity. Report residual `E(t)-E(0)-W_ext(t)+D(t)` when all terms are supported; otherwise mark unavailable components and show raw mechanical energy, not an invented zero. Sampling coarseness changes measurement accuracy; integrate work internally at a documented step quadrature or report estimates and resolution. A `Metric` carries units, support state, algorithm revision, sample count, scope, normalization and warnings. For frequency estimate use zero crossings or fitted peaks and require sufficient cycles; reject aliasing assumptions rather than label an arbitrary peak fundamental. Data gaps and undefined values use masks/nulls, not JSON NaN.

## 4. Data contracts and public interfaces

### 4.1 Project and scene schema (v1)

The native project is UTF-8 JSON with extension `.aphys.json`. Use strict JSON (reject duplicate object keys and nonfinite numeric literals). A directory or portable bundle may hold supplementary assets and results, but the scene never requires an absolute host path. Include `schema_version`, immutable project ID, human-readable title, scene revision, unit system, world, bodies, force registry, constraints, probes, solver and display settings. Each body has a stable unique ID, kind (`point`, `dynamic`, `static`, `kinematic`), state, geometry and material as applicable. Force and constraint references must resolve; disallow cross-backend combinations. Point body radius is presentation-only unless a future explicit collision model is selected. Static/kinematic body mass and inertia are absent, not zero or infinite placeholders. Geometry: circle radius, segment endpoints with positive radius, polygon with 3–64 noncollinear convex CCW vertices. Validate absolute coordinates and inertia about COM; test translation invariance. Require all unused variant fields absent or explicitly documented. A typical valid scene is below; complete schema must be generated and committed from the chosen authoritative model.

```json
{
  "schema_version": 1,
  "project_id": "spring-lab",
  "revision": 0,
  "title": "Mass on a spring",
  "units": "SI",
  "world": {"dimension": 2, "gravity": [0, 0]},
  "backend": "point",
  "bodies": [{"id":"m1","kind":"point","mass":1.0,"position":[1.0,0.0],"velocity":[0.0,0.0]}],
  "forces": [{"id":"s1","type":"spring_anchor","body":"m1","anchor":[0.0,0.0],"k":4.0,"rest_length":0.0,"damping":0.0}],
  "constraints": [],
  "probes": [{"id":"x1","body":"m1","quantity":"position.x"}],
  "solver": {"method":"verlet","dt":0.005,"steps":2000,"sample_stride":4,"seed":0},
  "display": {"theme":"laboratory","show_grid":true,"show_trails":true}
}
```

World gravity is one global field; no double application through a separate uniform-gravity force unless explicitly modeled as an additional independent field. `body.position` is COM; `angle` and `angular_velocity` are required for rigid dynamics. IDs match `[A-Za-z0-9_-]{1,64}`, no path significance. Named force discriminants include `constant`, `linear_drag`, `quadratic_drag`, `spring_anchor`, `spring_pair`, `sinusoidal`, `mutual_gravity`. Named constraints include `pivot`, `pin`, `slide`; only rigid backend supports these in A–F. Each has body IDs or world anchor, local coordinates and explicit limits. Units in scalar fields are determined by schema; input UI conversions never affect stored quantities. Reject unknown required versions; support forward migration only with transactional copy and explicit report. Preserve old source bytes. No executable expressions, pickle, arbitrary module names, or plugin import paths in project files.

### 4.2 Run and artifact schema

A run directory contains `manifest.json`, copied canonical `project.json`, `trajectory.npz` for small runs or numbered safe NumPy chunks, `events.jsonl`, `metrics.json`, `diagnostics.json`, and optional exports. Trajectory layout: `time: (T,)`, `position,velocity: (T,N,D)`, `angle,omega: (T,N)` when rigid, masks for nonapplicable fields, `body_ids` UTF-8 in manifest not object arrays. `float64` little-endian for interchange, arrays C-order; explicitly reject object dtype and never `allow_pickle=True`. Body identity fixed throughout initial runs; later topology changes require versioned schema. Strict monotone time (one state per sample), event times may repeat with stable event sequence; event payload stores pre/post impulse and body IDs where supported. Fields include actual timestep, step index, units, frame, shape and dtype. Final manifest records status, `scene_hash`, configuration hash, run ID, source revision, solver info, seed, environment, ordered file paths and SHA-256, actual start/end scientific time, warnings, termination reason and metric definitions. Hash excludes machine timestamps for deterministic semantic comparison; distinguish file byte hash from semantic state digest. Canonical encoding uses sorted keys, compact separators, UTF-8, strict finite floats and documented version. Do not promise cross-language RFC8785 compatibility unless actually implemented and tested.

CSV has tidy long rows `time_s,body_id,x_m,y_m,vx_m_s,vy_m_s,theta_rad,omega_rad_s` with optional columns and empty nonapplicable values. Metadata companion records units and project/run identity; no loss claims for CSV without round-trip tests. JSONL events are append-only and carry `event_id`, `step`, `time_s`, `kind`, `body_ids`, `payload`; sort equal times by sequence. For cancellation, staging manifest is recoverable and marks partial; failed finalization never overwrites a previous valid record. Atomic replacement uses same-filesystem temporary files and handles Windows file locks. Readers verify declared sizes, shape, dtype, digests and relative paths. Refuse traversal, symlinks, archive bombs, unsafe filenames, or expansion beyond configured limits; avoid extracting by default. Import plain JSON and declared numeric files only. Do not execute data-origin strings as commands or render unsanitized SVG markup in rich-text widgets.

### 4.3 Python SDK and CLI

SDK intended signatures (names normative; exact type declarations accompany implementation):

```python
from aetherphysics import load_project, validate, simulate, analyze, export
scene = load_project("examples/spring.aphys.json")
report = validate(scene)                 # structured issues with JSON paths
run = simulate(scene, output_dir="runs", on_progress=None, cancel_token=None)
metrics = analyze(run, metrics=["energy", "period"])
export(run, "svg", "spring.svg", view="energy")
```

Expose `Project`, `RunConfig`, `RunRecord`, `ValidationReport`, `Metric`, `SimulationError`, `Capabilities`, `compare_runs`, `sweep`, `load_run`. `simulate` never modifies scene; sync by default; callbacks receive immutable data or copies and may request cancellation but cannot mutate solver state. `validate` reports all independent input defects in stable order. Typed errors include `INVALID_SCHEMA`, `UNSUPPORTED_MODEL`, `SINGULARITY`, `NUMERIC_FAILURE`, `RESOURCE_LIMIT`, `DEPENDENCY_UNAVAILABLE`, `IO_ERROR`, `CANCELLED`. Record diagnostics even when an exception is raised. CLI shares SDK paths and provides shell-friendly JSON reports (stdout JSON only in `--json` mode, diagnostics stderr). No REST server requirement. CLI is installed as `aetherphysics` and supports:

```text
aetherphysics doctor [--json]
aetherphysics examples list
aetherphysics examples copy spring --out scene.aphys.json
aetherphysics validate scene.aphys.json [--json]
aetherphysics run scene.aphys.json --out runs/ [--json]
aetherphysics analyze runs/<run-id> --metric energy --json
aetherphysics compare runs/a runs/b --out comparison.json
aetherphysics sweep scene.aphys.json --parameter forces.s1.k --values 1,4,9 --out sweeps/
aetherphysics export runs/<run-id> --format svg --view scene --out scene.svg
aetherphysics export runs/<run-id> --format png --view energy --out energy.png
aetherphysics export runs/<run-id> --format csv --out trajectory.csv
aetherphysics export runs/<run-id> --format npz --out trajectory.npz
aetherphysics export runs/<run-id> --format mp4 --fps 30 --width 1920 --height 1080 --out lab.mp4
aetherphysics bundle runs/<run-id> --out lab.aetherbundle
aetherphysics gui [scene.aphys.json]
```

Exit codes: 0 success, 2 invalid arguments/schema, 3 unsupported model/dependency, 4 numerical/resource failure, 5 IO/export failure, 130 user cancellation. `doctor` checks package versions, backend imports, raster GUI availability, encoder and ffprobe capability, writable directories and offline readiness separately. Missing GUI/video extras do not invalidate headless capability; full release must demonstrate those lanes. Refuse overwrite by default; explicit `--overwrite` atomically replaces output only, not project or input. Paths with spaces and Unicode work on both systems. Tests execute the installed entry point from outside repo, not only `python -m` in source tree.

## 5. Desktop experience and exceptional scientific visualization

Design as a coherent instrument, not generic admin panels. A left scene tree groups bodies/forces/constraints/probes, center canvas is the physical world with calibrated axes and grid, right inspector edits selected entity and reports derived mass/inertia, bottom timeline and dockable synchronized plots. Top transport has play, pause, single step, reset, speed multiplier, simulation dt and backend indicator. Toolbar creates points, circles, convex boxes, walls, springs and pins with snap controls; inspector supports keyboard numeric entry for exact values. Project operations: New from template, Open, Save As, undo/redo (scene commands), duplicate, delete with reference validation, fit-to-view, export, compare. First launch shows meaningful built-in lab examples, not blank project. Pan/zoom are visual transformations only. Selection highlights body and linked traces, inspector labels show units and editable/read-only distinction. Invalid fields retain last valid compiled state and display validation errors; do not silently clamp physical parameters.

Use a visual grammar: slate/navy dark laboratory palette and white publication palette; distinguish force arrows (warm amber), velocity (cyan), acceleration (violet), displacement (neutral), trails (body color), and constraints (desaturated lines). Color-independent line styles and glyph labels; never rely solely on hue. Prefer local sans-serif system font fallback and mathtext for expressions, no downloaded fonts. Draw vector arrow scale legends with actual units and adjustable multiplier. Render trails with time fading, optional COM marker and barycentric frame; support trajectory line, phase portrait, energy partition, momentum drift, contact events and comparison plot with synchronized cursor. Plot downsampling uses min/max envelope per pixel for live display so spikes are visible; analytics always use original samples. Axis labels and zero baseline policies explicit. Plot line breaks across discontinuities or missing values. Provide log-scale only for positive quantities and explain clipping/undefined values. Uncertainty bands only where calculated, not ornamental.

Scientific scene rendering has layers in order: background, axes/grid, apparatus/walls, trajectories, body fills and outlines, springs/constraints, contact/force/velocity arrows, selection/probes, legend, annotations. Body position and rotation come from samples, not animation easing. A spring visual coil may stretch cosmetically between true endpoints; label scale and do not confuse coil graphic with a discretized spring simulation. Use high-DPI raster graphics and vector SVG from a shared scene primitive model. Optional orbit trails may decimate but show display resolution. A projectile experiment includes ground contact marker/time of flight; oscillator demo pairs physical motion with position/velocity phase portrait and energy; collision demo compares momentum before/after; gravity demo shows COM and orbit. All charts can export as a clean white background scientific plate or dark cinematic frame; no gradients that obscure quantitative readings. Keep consistent typography, padding, stroke width and labels across GUI and export. Use layout adaptivity rather than shrinking text below legibility.

Timeline shows simulation time vs output video time, event markers and range in/out. Seek uses binary search over saved times, interpolates continuous state for visual replay, never interpolates across impact impulses when pre/post data unavailable (use nearest causal sample and mark); angle interpolation uses unwrapped recorded angle. Contact overlays use recorded event information, not recomputed guesses. Playback speed scales wall-clock progression without altering integration dt; frame drops affect display only. Exports are deterministic in frame sampling, use `t_i=t_start+i*speed/fps`, define exclusive clip end and exact frame count (ceil duration/speed×fps with endpoint rules); use explicit rounding convention tested for integer boundaries. Provide 1280×720, 1920×1080, 1080×1920, custom bounded dimensions; portrait rearranges panels without cropping labels. MP4 default H.264 when local encoder supports it, otherwise supported MPEG-4 codec with truthful metadata; no silently renamed GIF. Run `ffmpeg` with argument list, no shell interpolation; feed numbered RGB/RGBA frames or pipe raw RGB with bounded memory. Check exit status, ffprobe duration/frame count/dimensions, first/last decoded frame and clean temp output. Encoder not found yields typed remediation and preserves run; PNG sequence remains available but does not count as MP4. Export manifest includes source run, clip range, scene camera, theme, fps, frame count, encoder version/codec, dimensions, and content hash. No synthetic footage represented as measured data.

## 6. Implementation campaigns A–F: initial functional release

Each subcampaign is a work packet with a concrete implementation surface and a measurable gate. All gates are mandatory for their campaign; thresholds are predeclared design acceptance targets, not claims that current code passes. Scientific tests must use an oracle independent of production formulas where feasible, and record tolerances and assumptions. Every item also inherits malformed input, deterministic repeat, finite outputs, documentation, and regression obligations applicable to it. Scope tests per commit; reserve full platform matrix for integration/release. Dependencies named at campaign level plus local order. Do not implement G–L in the initial sprint merely to increase feature count.

### Campaign A — Foundations, contracts and runnable kernel

#### A1 — Bootstrap and dependency discipline
**Implement:** pyproject, src layout, hashed locks for supported OS/Python, base and GUI extras, install scripts, minimal `doctor`, lint/type/test setup, notices and capability registry. Resolve wheels before committing a stack; prefer simple stdlib CLI or Typer only if it reduces complexity. **Gate:** clean venv install on Windows and Ubuntu, package import from unrelated directory with no Qt installed, `doctor --json` parses, unavailable optional dependency diagnosed, lock inventory contains every installed distribution and license. No application license inferred.

#### A2 — Typed projects and semantic validation
**Implement:** discriminated models, IDs, dimensional and referential constraints, strict JSON parser, schema v1, canonical hashing, safe path and migration primitives, revision semantics. **Gate:** round-trip spring and rigid scenes with stable semantic hash, at least 30 distinct invalid fixtures including duplicate keys/IDs, NaN, negative mass, orphan reference, nonconvex polygon, unsupported version and dimensional mismatch; no partially compiled scene. Equivalent reordered JSON objects hash identically, changed physical value changes hash.

#### A3 — Compiler and state ownership
**Implement:** compile validated scenes into ordered float64 SoA arrays, ID index, immutable configuration, force registry and capability validation; explicit copy/snapshot boundary, preflight size and backend constraints. **Gate:** round-trip body ID mapping for 50 shuffled scenes with identical compiled ordering; mutation of source or snapshot cannot alter active state; unsupported mixed backend fails before stepping; allocation estimate rejects >2 GiB and NaN never reaches backend.

#### A4 — Fixed-step integration spine
**Implement:** Euler, semi-implicit Euler, velocity Verlet, RK4, exact tick scheduler, callback/cancel, stride and final sample, basic uniform force/zero force. **Gate:** constant velocity and acceleration fixtures reproduce exact analytic position/velocity within 1e-10 scaled error for methods exact for that case; Euler shows expected first-order error rather than falsely exact trajectory. On oscillator smooth benchmark h=0.1,0.05,0.025 observed orders ≥0.8, ≥1.8, ≥3.6 for Euler/semi-implicit, Verlet, RK4 respectively in applicable asymptotic range. Reject velocity-dependent Verlet, nonintegral duration and nonfinite step.

#### A5 — End-to-end headless run and persistence
**Implement:** SDK, CLI validate/run/analyze skeleton with actual metrics, run lifecycle, staged chunks, manifest checksums, cancellation/recovery, initial free-fall example. **Gate:** documented installed CLI produces sealed record; SDK and CLI produce identical semantic state digest on same environment; killed/cancelled run not marked completed; corrupt chunk fails verification; final sample included when stride not divisor. No GUI import in headless process.

### Campaign B — Classical forces, oscillator experiments and adaptive integration

**Depends on A.** Deliver readable experiments with real physics before investing in interface polish.

#### B1 — Projectile and force composition
**Implement:** uniform gravity, constant force, linear/quadratic drag, named forces, projectile floor-crossing event as a termination event rather than rigid impact. Derive time of flight/range for level no-drag launch; permit arbitrary initial height and initial downward velocity. **Gate:** no-drag example v=10 m/s at 45°, g=9.80665 gives range v²/g to relative 1e-5 using accurate integration/event localization; linear-drag terminal velocity converges to mg/c within 1% at 5 time constants; velocity sign and zero-gravity limits checked. Ground crossing at initial time handled explicitly.

#### B2 — Springs and elementary oscillators
**Implement:** anchor/pair springs, axial damping, single oscillator analytic model, energy and phase trajectories, sine forcing. Distinguish zero-rest and nonzero-rest singular cases. **Gate:** m=1, k=4, c=0, x0=1 period π to within 0.1% over ten cycles with adequate step; analytic under/critical/overdamped solutions agree to 1e-5 scaled error via adaptive backend after B4; equal-opposite force pair residual ≤1e-12 relative; drag/spring damping cannot inject work except roundoff tolerance.

#### B3 — Coupled oscillation and modes
**Implement:** linear 1D two-mass spring chain as a constrained experiment template in point backend (initial y, vy and net y force zero), mass/stiffness assembly and SciPy generalized eigenproblem; use matrix-based analytical reference independent of time stepping. **Gate:** equal m,k fixed ends gives squared frequencies k/m and 3k/m; eigen residual normalized ≤1e-10 and mass orthogonality ≤1e-10; antisymmetric initial condition excites corresponding mode within 1e-3 leakage; zero/negative eigenvalues handled explicitly; no invented normal modes for nonlinear springs.

#### B4 — Adaptive integration and event semantics
**Implement:** solve_ivp RK45/DOP853 adapter, component tolerances, fixed output grid, bounded solve segments, event direction/terminal rules and solver diagnostics. Ensure repeated initial-root detection cannot loop. **Gate:** DOP853 harmonic and projectile trajectories agree with analytic references within 1e-8 scaled under configured tolerances; event time error ≤1e-7 s on known crossing; deliberately small max-step event fixture demonstrates resolution dependence; unsuccessful solve and cancellation return typed status; no extrapolated sample beyond terminal event.

#### B5 — Diagnostics and guided mechanics catalogue
**Implement:** energy/momentum/work metrics, period estimate, force and acceleration probes, convergence comparison and original examples (free fall, projectile drag, spring, damped, driven, coupled). Provide equations, prediction, controls and observed quantities per lab. **Gate:** conservative Verlet oscillator relative energy envelope ≤2e-3 for dt=0.02 and 100 periods; linear-drag work balance residual ≤1e-3 normalized with declared quadrature; no fake balance for unsupported force; each six lab presets validates/runs headless and has explanatory metadata plus independent expected metric.

### Campaign C — Rigid bodies, rotation, impact and constraints

**Depends on A; B diagnostics interfaces reused.** Keep contact tests separate from smooth-system accuracy tests.

#### C1 — Rigid2D adapter and geometry
**Implement:** Pymunk space construction, dynamic/static/kinematic, circle/box/convex poly/segment, COM/inertia conversion, force-at-point and torque, fixed steps and deterministic construction. **Gate:** free rotating body angle agrees with θ0+ωt within 1e-8 scaled in contact-free scene; circle moment matches 0.5mr²; box moment matches m(w²+h²)/12; zero geometry and invalid poly rejected. Same-engine repeat on pinned single-thread environment yields same state digest in fixtures.

#### C2 — Isolated contacts and restitution
**Implement:** collision material combining, contact event capture, analytic impact oracle outside native adapter, initial penetration policy, high-speed guard, hit/rebound visual event fields. **Gate:** head-on two circles m=1 and 2, e effective 1/0.5/0 meet predicted post-impact normal velocities within 2% of incident speed with dt ≤1/1000 and collision slop settings recorded; isolated momentum error ≤1e-6 normalized, energy loss within 3% incident kinetic scale. Separating pair no impulse; high-speed thin-wall test warns/rejects rather than silently passes through.

#### C3 — Friction, torque and rolling demonstrations
**Implement:** tangential impulse visualization, frictionless/sliding comparison, offset force, incline and rolling scene, static equilibrium diagnostic. **Gate:** frictionless oblique impact preserves tangential relative speed within 1e-3 scaled; sliding block deceleration agrees with μg within 5% after transient; solid disk rolling down incline at nonslip condition approaches a=(2/3)g sin α within 5% over a stated interval. External torque angular acceleration agrees with τ/I within 1e-6 scaled in isolation. Effective material factors explicitly tested.

#### C4 — Elementary mechanical joints
**Implement:** pin distance, pivot and slide limit with world/body anchors, joint configuration and constraint residuals, rigid pendulum and two-link apparatus. **Gate:** pivot pendulum small-angle period within 1% of 2π√(I_p/(mgd)) with θ0≤0.05 rad, measured over five periods; pin distance residual ≤1% of reference length after initialization; slide limit violation ≤1% span in named slow fixture; impossible or contradictory geometry yields warning/error rather than solver assertion.

#### C5 — Contact stress, diagnostics and lab gallery
**Implement:** collision count, impulse history, penetration/constraint plots, reproducible stack, Newton's cradle qualitative demo (not exact simultaneous-impact claim), billiards and incline; timestep refinement report. **Gate:** resting five-box stack under gravity for 10 s stays within 2% body width penetration and ≤0.05 m/s final max speed on named geometry and solver settings; refinement h→h/2 does not worsen isolated impact error beyond declared noise floor; 100-body seeded scene finishes without NaN; disclose cases exceeding contact fidelity limits rather than clipping or hiding.

### Campaign D — Gravity, measurement and experiment management

**Depends on A–B; C contact engine not used for direct gravity.**

#### D1 — Direct gravitational kernel
**Implement:** pairwise force and potential with softening, stable accumulation, tiled vectorization, minimum-distance checks, COM and angular momentum. No collision/merger default. **Gate:** independent scalar pair loop matches tiled forces/potential for 100 random systems within 1e-11 relative or scaled absolute tolerance; translation/rotation/permutation tests; two-body equal-opposite residual ≤1e-12 normalized; ε=0 coincidence errors and softened coincidence finite; peak memory measured to avoid full N² array.

#### D2 — Orbital mechanics laboratory
**Implement:** barycentric binary and three-body examples, circular/elliptical initial conditions, orbital element diagnostics only where model assumptions hold, Verlet and adaptive comparisons. **Gate:** normalized circular binary total μ=1, separation 1, ten periods with h≤0.005 yields radial deviation ≤1e-3 and relative energy envelope ≤1e-4; barycenter displacement ≤1e-8 characteristic length; elliptic e=0.4 period error ≤0.2%. Three-body chaos presented with finite-time convergence, not exact long-term trajectory guarantee.

#### D3 — Probes and quantitative comparison
**Implement:** user-selectable observable registry, event-derived period, extrema, RMS, integrated work, synchronized comparison of runs on common overlapping time interval and compatible units; no extrapolation. **Gate:** compare known sinusoid with shifted phase and known RMS/period within 0.5% for ≥10 cycles at adequate sample rate; refuse disjoint time or mismatched dimensions; missing field yields explicit unsupported state. Event samples not linearly smeared into contact metrics.

#### D4 — Parameter sweeps and reproducible experiments
**Implement:** typed path selection by stable ID, explicit values/grid, bounded sequential runs, seed policies, per-run manifest, result table and best/failed results. No arbitrary Python expressions. **Gate:** spring k=1,4,9, m=1 produces periods 2π,π,2π/3 within 0.2%; same inputs/order generate equivalent result hashes; invalid member reports failure without overwriting successful runs; cancellation stops scheduling, partial summary valid; cap tested on oversized Cartesian product.

#### D5 — Scientific cross-check suite and lab packaging
**Implement:** independent analytical/reference fixtures for A–D, numerical error reports, original gravity, collision, oscillation and comparison experiment templates; document approximation and measured-vs-computed terminology. **Gate:** ≥12 runnable labs, each with a specific observable and acceptance predicate; independent oracle tests do not import production force/integrator implementations; golden fixtures have derivation/source and regeneration procedure; deliberate force sign, doubled gravity and missing impulse mutations each fail relevant tests.

### Campaign E — Desktop studio and scientific graphics

**Depends on validated A–D service interfaces.** No duplication of physics in Qt.

#### E1 — Workspace, scene editor and persistence
**Implement:** dockable layout, templates, tree, inspector, canvas, creation/deletion, undo/redo, save/open, numeric units, keyboard shortcuts and accessibility labels. **Gate:** automated Qt test creates a body and spring, edits k, undo/redo, saves and reloads equivalent project; invalid reference removal prompts or atomically removes linked entities; resize 1024×768 and 1920×1080 without obscuring transport; headless Qt offscreen smoke plus actual desktop procedure on both OS.

#### E2 — Run controller and timeline
**Implement:** worker and queued immutable snapshots, play/pause/step/reset where supported, cancellation, run history, replay and event markers, explicit distinction between replay and simulation. **Gate:** fixed-step single step advances exactly one dt, pause advances no tick, speed multiplier cannot alter run digest; cancel 10⁶-step fixture returns within 1 s for bounded simple workload on reference machine; close during run leaves valid partial status and no orphan worker. Adaptive controls correctly disabled/limited.

#### E3 — Physical viewport and overlays
**Implement:** QPainter-based geometry, world-screen transforms, grid, trail, arrows/legend, contacts, COM, springs, camera fit and selection, light/dark themes. **Gate:** projection/inverse error <1e-9 world units in nominal viewport, y orientation correct, force arrow direction agrees with independent fixture, body positions match sample to pixel tolerance; 10 reference screenshots reviewed for clipping, scale, legibility, color-independent cues. Pan/zoom not changing solver hash.

#### E4 — Scientific plots, linked inspection and comparisons
**Implement:** PyQtGraph position/velocity, energy, phase, momentum, contact/constraint traces, synchronized cursor and selected body, comparison and sweep panels. **Gate:** click selected time links canvas and plots within one saved sample; full-data statistics unchanged by decimation; synthetic narrow impulse remains visible after min/max decimation; missing quantity and mismatched units shown honestly; 100k point plotted without UI freeze >250 ms on reference target (measure, report misses).

#### E5 — Guided laboratories and polish
**Implement:** gallery with original thumbnails, experiment explanation, controls, prediction vs measurement, reset and export shortcuts, onboarding and error remedies, coherent theme and keyboard navigation. **Gate:** user can open spring, change mass, run, read period and export plot in ≤8 intentional UI actions after launch; all ≥12 labs load via gallery; automated interaction covers 3 representative labs; actual review checks text contrast ≥4.5:1 for normal text, axes labels and non-color state cues, no inert advanced controls.

### Campaign F — Exports, ecosystem interfaces, operational release

**Depends on A–E.** This is the v1.0 candidate only after all 30 gates are evaluated.

#### F1 — Data and evidence exports
**Implement:** CSV, NPZ, JSON/JSONL metrics and events, portable bundle with manifest/hashes, safe import/validation and deterministic metadata. **Gate:** round-trip a 1001-sample scene, numeric equality within float serialization tolerance, body IDs and masks intact; invalid digest, traversal archive and object array rejected; verify CSV row count and units independently; partial run explicitly labeled in all export formats supporting metadata.

#### F2 — Publication graphics
**Implement:** shared scene primitive export, SVG/PNG charts and scene plates, fonts and mathematical annotations, presets, transparent or solid background, bounded dimensions. **Gate:** XML parser accepts SVG, no external URLs/scripts; vector primitives rather than full embedded screenshot for scene and standard line plots; PNG dimensions correct; compare world-to-pixel landmarks within 2 px; gallery of at least six exported scientific plates reviewed for no label overlaps and readable scales.

#### F3 — Scientific video renderer
**Implement:** clip/time mapping, scene+chart layouts, raster frame sequence or streaming pipeline, ffmpeg adapter, progress/cancel, portrait/landscape settings and video metadata. **Gate:** 10 s at 30 fps yields 300 frames, 1920×1080, duration 10±1/fps s by independent ffprobe; decode first and last frame, verify corresponding time and position; portrait 1080×1920 without crop; absent encoder typed error; cancel removes incomplete MP4 or labels partial, leaves run intact. Verify on CPU both OS.

#### F4 — SDK, CLI and ecosystem exchange
**Implement:** complete documented commands, versioned capabilities, export/import fixture bundles as §8, AetherScholar report metadata, AetherGrid coupling and AetherMathStudio data/equation descriptors without requiring siblings installed. **Gate:** all documented commands run in clean install against fixtures; external-like fixture validator reads bundle, rejects wrong unit/version, verifies hashes; same scientific config yields equivalent result from SDK/CLI/GUI; absent siblings do not impair standalone use. Do not claim real sibling integration until counterpart tests executed.

#### F5 — Release evidence and portability
**Implement:** complete README with actual gallery, tutorials, science/limits, install/uninstall/doctor, offline wheelhouse workflow, release CI and evidence ledger, performance scripts and artifact verification. **Gate:** final exact-head Windows/Ubuntu matrix passes applicable tests including video, no-network smoke, packaging and scientific suites; at least one actual desktop run per supported OS or mark desktop platform claim unverified; every A1–F5 gate linked to raw output and candidate SHA; no open hard failures; publish only authorized draft PR/release action. Report target performance misses and honest scope rather than broaden claims.

## 7. Advanced campaigns G–L: complete expansion roadmap

These are separately releasable expansions, not placeholders to ship in v1.0. Preserve A–F behavior and schemas. Add versioned capabilities, explicit backend availability, migrations and independent verification before enabling each feature. Dependency topology: G after F; H after F; I after G and B; J after I and H; K after F with individual feature dependencies G–J; L after G–K. Execute alphabetically unless a documented dependency and isolated branch justify another ordering. Every gate includes required existing regressions, explicit resource budget and evidence manifest. Optional native/GPU lanes require actual hardware or platform evidence before claims.

### Campaign G — Three-dimensional rigid and articulated mechanics

#### G1 — Spatial state and rotational algebra
**Implement:** schema v2 with dimension=3, orientation quaternion `(w,x,y,z)` unit norm, world angular velocity, body inertia tensor symmetric positive definite, body-to-world transform and capability-preserving v1 migration. Use SciPy Rotation with explicit quaternion-order conversion. **Gate:** 1000 seeded rotations preserve vector norms to 1e-12 relative; composition/inverse match independent Rodrigues fixtures; q and −q render identically; reject zero/nonunit grossly invalid quaternion and nonphysical inertia (principal moments must also obey triangle inequalities); v1 scene digest semantics unchanged after migration.

#### G2 — MuJoCo spatial backend
**Implement:** optional adapter producing a restricted generated MJCF model from typed scene, CPU headless simulation, sphere/box/capsule shapes, inertial properties, static/dynamic bodies, explicit integrator/contact options; forbid untrusted XML includes/assets. Distinguish engine quaternion/qvel conventions. **Gate:** headless gravity and torque-free spherical body match analytic motion within 1% at declared dt; mass, inertia and pose match compiled model; no renderer imported in compute lane; absent module returns unsupported; actual Windows/Ubuntu wheels and license evaluated before promotion.

#### G3 — Articulated mechanisms
**Implement:** hinge, ball, slider and fixed joints, joint limits, local axes, actuator-free pendulum and linkage examples, joint coordinates and reaction diagnostics only where calibrated. Handle singular kinematic configuration. **Gate:** single hinge small-angle period within 1% of analytic formula, slider translation along axis within 1e-5 characteristic length, locked joint relative transform remains within 1e-5 in slow fixture; double-link trajectory compared over short horizon with independently derived Lagrange equations to 1% scaled error. Do not equate engine actuator force with measured reaction.

#### G4 — Robust contact and substep policy
**Implement:** explicit substep planning from geometry and velocity bounds, impact bracketing for isolated planar circle/segment and sphere-plane cases where analytic time of impact is valid, 3D contact diagnostics, adaptive guard and reproducible settings; never market as general CCD. **Gate:** exact isolated swept circle-plane event time within 1e-6 s; high-speed test either detects collision or rejects unsupported regime; energy/momentum bounds in isolated impact matched to configured compliant model, not exact restitution unless supported. Deliberately test grazing, simultaneous and initially overlapping contacts.

#### G5 — Spatial viewport and experiments
**Implement:** CPU software-projected 3D viewport with depth-aware ordering or z-buffer rasterization, orbit camera, orthographic/perspective projections, axis triad, contact and torque overlays, articulated gallery; optional native renderer separately. **Gate:** known projection landmarks within 2 px, camera changes do not affect run, near-plane clipping handled, occlusion verified with overlapping primitives; export three 3D experiments to PNG and MP4 on CPU. Report rendering limits for complex meshes rather than claiming CAD fidelity.

### Campaign H — Advanced celestial and Hamiltonian dynamics

#### H1 — Geometric integrator expansion
**Implement:** symplectic kick-drift splitting, fourth-order composition only for smooth separable autonomous Hamiltonians, exact time reversibility test, independent high-accuracy DOP853 comparator; expose negative substeps and disallow event/contact/dissipation use. **Gate:** oscillator time reversal returns to initial state within 1e-10 scaled for 1000 moderate steps; fourth-order observed slope ≥3.6 in non-roundoff regime; energy envelope and phase error plotted separately over 1000 periods; incompatible force rejected.

#### H2 — Close encounter policy and adaptive reference
**Implement:** close-approach monitoring, event-bracketed stop, adaptive DOP853 high-accuracy reference, nondimensionalization and optional REBOUND comparison if licensing and installation are suitable. No implicit collision or merge. **Gate:** eccentric two-body e=0.9 pericenter/time reference agrees within 1e-4 scaled with sufficiently strict tolerance; planned stop before declared singular radius for specified bounded-speed fixture; tighter tolerance improves measured finite-horizon error in benchmark. Unsupported event guarantees disclosed; preserve failed cases.

#### H3 — Hierarchical gravity acceleration
**Implement:** deterministic quadtree/octree Barnes–Hut for positive masses, opening criterion s/d<θ, direct leaf evaluation, never approximate a node containing target, bounded depth and coincident buckets; exact direct baseline retained. **Gate:** seeded diffuse and clustered fixtures N=100,1000,5000 record RMS, p99 and max force error vs direct, target RMS ≤1% at selected θ on diffuse fixture and explicit worst-case reporting; θ→0 agrees with direct to 1e-10 scaled; adversarial coincident/deep tree terminates. Do not claim exact pair momentum conservation for asymmetric tree traversal; track drift.

#### H4 — Phase space, stability and chaos
**Implement:** Poincaré sections with signed directional crossing/interpolation, finite-time Lyapunov estimates using renormalized perturbations or variational equations, energy surface projection, ensemble sensitivity; declare norm and perturbation scale. **Gate:** harmonic oscillator section returns same phase point within 1e-4 and near-zero finite-time exponent (<0.01 inverse time for calibrated long fixture); linear unstable system exponent recovers known λ within 2%; step/perturbation sensitivity reported, double pendulum divergence not presented as solver failure or proof of chaos alone.

#### H5 — Orbital experiment exchange
**Implement:** planar/spatial trajectory fixtures, restricted three-body examples, rotating frame transform with velocity correction Ω×r, Jacobi diagnostic only for circular restricted unsoftened model; AetherCosmos-compatible proposed descriptors, no live ephemerides dependency. **Gate:** transform round-trip state error ≤1e-10 scaled, Jacobi drift ≤1e-5 for specified smooth restricted test with DOP853; nonrestricted model disables diagnostic; exported orbit bundle preserves reference epoch/time origin, frame and units. Astronomy-specific truth remains AetherCosmos responsibility.

### Campaign I — Symbolic, constrained and continuum-adjacent mechanics

#### I1 — Lagrangian mechanics compiler
**Implement:** typed safe expression AST and trusted SymPy mechanics for small generalized-coordinate systems, `L=T−V`, Euler–Lagrange `d/dt ∂L/∂qdot−∂L/∂q=Q_nc`; generate numerical mass matrix and forcing, solve linear system rather than explicit inverse; no arbitrary eval or untrusted lambdify text. **Gate:** simple pendulum and two-link equations agree with separately derived references on 100 states to 1e-10 scaled; singular mass matrix returns typed failure; AST injection and dimension mismatch rejected; persist equations and codegen version.

#### I2 — Holonomic constraints and DAE-quality integration
**Implement:** small smooth systems with g(q)=0 and J, multiplier solve `[M Jᵀ; J 0][a;λ]=[f;−Jdot v]` under chosen sign convention, position and velocity projection with documented tolerances, rank deficiency detection. Explicitly limited to smooth equality constraints, not unilateral contacts or general index-3 DAE solver. **Gate:** Cartesian pendulum length and tangency residual ≤1e-7 scaled for 10 periods with projection, period within 0.1% analytic small-angle; duplicated constraints detected; report projection energy change; refinement decreases trajectory error.

#### I3 — Stiff dynamics and damping
**Implement:** SciPy Radau/BDF with analytic or finite-difference Jacobian, component scaling, solver counters, stiffness examples and explicit method choice, no automatic hidden tolerance relaxation. **Gate:** diagonal stiff test eigenvalues −1, −1000 with exact exponentials agrees ≤1e-6 scaled under configured tolerances; high-stiffness oscillator compared against analytic eigen solution; record nfev/njev/nlu and failure diagnostics; incompatible discontinuous contact rejected by smooth solver.

#### I4 — Mass-spring lattices and elastic wave laboratory
**Implement:** sparse spring network, masses and fixed/free boundary nodes, elastic energy, damping, optional linearized sparse normal modes, wave packet and dispersion plots; not a certified continuum/FEM solver. **Gate:** fixed-end uniform 1D chain frequencies `2 sqrt(k/m) sin(jπ/[2(N+1)])` within 1e-8 relative; symmetric modes mass-normalized; damping power nonpositive; lattice wave speed in long-wavelength regime within 5% of spacing×sqrt(k/m); disconnected graph zero modes handled explicitly.

#### I5 — Rotating frames and non-inertial experiments
**Implement:** prescribed translation and rotation with centrifugal, Coriolis and Euler terms, coordinate transformations and frame-tagged forces; Foucault-like ideal demonstration with assumptions. **Gate:** inertial straight-line state transformed into constant rotating frame matches integrated fictitious-force path within 1e-5 scaled; Coriolis instantaneous power zero within 1e-12 scaled; zero rotation recovers inertial case; variable angular velocity fixture checks Euler sign. No double-counting inertial forces when importing transformed data.

### Campaign J — Experimental inference, uncertainty and sensitivity

#### J1 — Measurement import and calibration
**Implement:** local CSV time/position/velocity data with units, missing masks, uncertainty columns, monotonic timestamp validation, scale/offset calibration and optional manually selected landmarks. No camera tracking in scope unless separately evidenced. **Gate:** synthetic calibrated trajectory recovered within 1e-10 scaled; duplicate/nonmonotone times and incompatible dimensions produce actionable diagnostics; missing rows excluded explicitly and raw data retained with hash; no fabricated measurement provenance.

#### J2 — Parameter identification
**Implement:** SciPy least_squares for bounded mass/spring/damping/drag parameters, explicit residual normalization and data alignment, optimizer termination, identifiability diagnostics using Jacobian SVD. **Gate:** noiseless oscillator k,c recovered within 0.5% for identifiable experiment with known mass; noisy seeded case reports error and residual distribution; unidentifiable simultaneous scaling of m,k,c is detected via rank/conditioning, not reported as uniquely solved. Preserve initial guess and bounds.

#### J3 — Monte Carlo propagation
**Implement:** typed distributions (uniform, normal with explicit truncation policy, discrete), correlated samples via validated covariance, PCG64 SeedSequence child streams, quantile bands and failed-sample accounting. **Gate:** linear map of Gaussian input reproduces theoretical mean/variance within predeclared statistical bounds (e.g. 4 standard errors with N=10000); deterministic seeds and order-independent per-member IDs; invalid covariance rejected; failed members shown and not silently excluded from probability claims. Distinguish prediction intervals and confidence intervals.

#### J4 — Sensitivity and optimization
**Implement:** central finite differences with scale-aware steps and refinement, optional analytic/symbolic sensitivities from I1, bounded optimization via SciPy, objective constraints and budget. **Gate:** sensitivity of period `dT/dk=−T/(2k)` recovered within 0.5% at well-conditioned point; derivative refinement report and discontinuity warning; known quadratic bounded optimizer reaches analytic minimizer within 1e-5 scaled; failed or infeasible solves never label optimal. No global optimum claim from local solver.

#### J5 — Reproducible virtual laboratory reports
**Implement:** experiment recipe containing hypotheses, variables, predictions, raw observations, numerical methods, uncertainty, limitations and artifact digests; compare experiment runs, export Markdown plus machine-readable evidence bundle. **Gate:** report regenerated from same sealed data preserves numeric values and hashes; tampered input rejected; distinction between observed physical data and simulated values present in every relevant report; independent fixture reproduces identified parameter estimates, plots and uncertainty metadata.

### Campaign K — Ecosystem federation and advanced visual storytelling

#### K1 — Common exchange SDK and schema negotiation
**Implement:** `aether.exchange/1` adapter layer, capability query, version negotiation, import/export registry, content hashes and typed quantities/frames. Provide independently runnable reference fixture consumer without requiring all repos. **Gate:** schema tests for version ranges, unknown optional extension preservation, unknown mandatory capability rejection, 100 generated round-trips and corrupt hash failure; real counterpart compatibility claim requires both sides tested at pinned revisions.

#### K2 — AetherGrid mechanical co-simulation
**Implement:** named effort/flow ports (force/velocity, torque/angular velocity), fixed macro-step sample-and-hold handshake, deterministic ordering, explicit time synchronization and energy transfer accounting. Initial coupling one-way; bidirectional only if both engines implement contract. **Gate:** prescribed input force on mass yields analytic velocity and displacement to documented discretization tolerance; coupled power sign opposite at ports, energy residual decreases with macro-step refinement for benign fixture; algebraic loop rejected unless explicitly solved. No unconditional stability claim.

#### K3 — AetherMathStudio and AetherControl coupling
**Implement:** typed equation AST, trajectories, Jacobian/state-space linearization export and controller input/output exchange with sample timing, saturation and causality; controllers remain AetherControl-owned. **Gate:** oscillator linearization A=[[0,1],[−k/m,−c/m]], B=[[0],[1/m]] matches finite differences within 1e-6 scaled; sample-and-hold control fixture matches independent recurrence; wrong matrix order, dimensions and future-time input rejected. Unavailable sibling returns a documented file workflow, not an inert UI control.

#### K4 — Scientific film and storyboard composition
**Implement:** declarative clips, camera keyframes (visual only), annotation tracks, pause/freeze and explicit playback scaling, synchronized multi-view charts, equation captions; export transparent overlays and timeline manifest for AetherRendering/AetherMotionStudio/AetherCartoonStudio. **Gate:** two clips with different speeds preserve source timestamps, 30 fps expected frame count and correct transition boundaries; no eased physical coordinates; exported overlay alpha and labels checked at three resolutions; camera interpolation deterministic independent of solver. Audio optional and separately licensed.

#### K5 — AetherScholar research exchange
**Implement:** report adapter with citations/provenance, experiment recipes and reproducibility capsule including commands, source revisions, dependency inventory and measured/simulated labels; import paper-derived model parameters only as user-confirmed structured data. **Gate:** independent reader reconstructs run and verifies expected metrics within tolerance; missing citation/parameter provenance visibly marked unknown; no fabricated DOI, bibliography, experimental validation or external service calls; actual sibling exchange tested before compatibility label.

### Campaign L — Performance, reliability and advanced release

#### L1 — Profile-guided CPU optimization
**Implement:** profile real workloads; optimize tiled gravity, array copies, force evaluation and plot updates only after correctness. Consider Numba/C++ only when wheel/build evidence justifies them; preserve reference kernels. **Gate:** benchmark three regimes with same accuracy/semantics and raw repetitions; target ≥1.5× median speedup on one identified bottleneck without >5% regression in other priority workloads on reference host; if not achieved report loss, retain best verified path. Correctness gates override all speed goals.

#### L2 — Optional accelerator backend
**Implement:** capability-detected CuPy or other justified backend for batched independent point experiments/gravity, explicit dtype and reduction order, transfer costs and deterministic CPU fallback before run; no mid-run silent switch. **Gate:** actual GPU execution on named hardware with reference CPU scaled error ≤1e-8 for float64 deterministic fixture, document device precision; benchmark includes host-device transfer and initialization, target ≥2× end-to-end in declared regime only if observed; CPU-only install and fallback tested. Without GPU hardware mark GPU UNVERIFIED, do not claim accelerator complete.

#### L3 — Large experiments and checkpoint recovery
**Implement:** bounded subprocess sweep executor, per-job seed derived from stable ID, atomic checkpoint/restart for supported pure integrators, resource estimates, cancellation and backpressure. Engine-based checkpoints require full hidden solver state or replay from tick zero; never pretend position/velocity alone suffices. **Gate:** interrupt/resume a point run at tick 500 yields same semantic digest as uninterrupted run; 100-member sweep worker count changes no per-run output; disk-full/worker crash leaves prior artifacts intact; max concurrency and memory caps enforced.

#### L4 — Numerical assurance and portability hardening
**Implement:** fuzz parsers, property tests, mutation tests, differential oracles, dependency/ABI upgrade test matrix, memory leak and long-run checks; regression ledger and independent assurance review. **Gate:** at least 1000 seeded property cases per critical pure kernel class; known semantic mutants (sign, timestep, force duplication, quaternion order, damping direction, wrong constraint frame) killed; 1-hour mixed run/replay/cancel stress without unbounded growth (record RSS trend and cap); all prior hard gates pass on exact release revision. Fuzz failures minimized and preserved.

#### L5 — Advanced product release and archival reproducibility
**Implement:** consolidate G–L, capability-aware UI and SDK docs, complete scientific gallery, reproducible wheelhouses, signed/hash-verified local artifacts as authorized, migration and compatibility report, benchmark dossier and causal handoff. **Gate:** all 60 gates have exact-revision evidence or explicit user-accepted deviations, optional lanes truthfully marked and not enabled if unverified; complete CPU matrix and optional hardware results separated; v1 projects open and reproduce baseline fixture metrics; independent reviewer can rerun documented commands using archived dependencies. No release/merge without explicit authority.

## 8. Proposed cross-engine contract

All engines should remain standalone. AetherPhysics does not require the other Aether repositories to build. Initial F4 implements a file-level exchange envelope; K implements live/process coupling only where both participants support it. Do not invent sibling API methods; inspect actual repositories at integration time and adapt via ADR. The envelope is JSON plus relative data files, optionally ZIP under limits, with `format: "aether.exchange"`, `version: 1`, `producer`, `producer_version`, `source_revision`, `kind`, `run_id`, `time_basis` (seconds from explicit origin), `frame` (dimension, handedness, axes and origin), `quantities` (name, units, dtype, shape, file and checksum), `required_capabilities`, `extensions`, and `provenance`. Consumer rejects unsupported required capability, unknown major version or unit/frame mismatch, but may preserve unknown optional extension. Explicit conversion functions return a new artifact with lineage, never mutate source. Use JSON fixture validation and independently constructed fixture consumers. NPZ/CSV data follow §4; no Python object serialization.

| Engine | Boundary | Ownership and integration test |
|---|---|---|
| AetherGrid | Named mechanical ports and trajectories; later co-simulation | Grid owns network scheduling and connections; Physics owns motion. Force/velocity power has sign convention, monotone timestamps and sampled-input semantics. K2. |
| AetherMathStudio | Typed equations, parameter domains, arrays, phase plots, Jacobians | MathStudio owns symbolic exploration; Physics owns chosen model and solver. No arbitrary expression evaluation. K3. |
| AetherScholar | Experiment recipe, scientific figures, data, citations, manifests | Scholar owns literature/reports; Physics provides numerical evidence and limitations. K5. |
| AetherAtlas / AetherCosmos | Georeferenced or orbital trajectories with declared frames/time | Never equate screen xy with longitude/latitude or inertial coordinates; transforms explicit; H5. |
| AetherControl / AetherCircuit | Plant state-space and sampled control, force/torque input; electromechanical ports later | Control owns feedback synthesis; Circuit owns electrical network; power exchange and causal timing explicit. K3; no implicit ideal actuator efficiency claim. |
| AetherMolecule / AetherLife / AetherFluid | Optional trajectory/force field interchange, not shared solver | Domain units and approximations explicit (e.g. molecular lengths not metres by assumption); no automatic integration of incompatible models. F4 generic schema; future domain-specific adapters only after validation. |
| AetherRendering / MotionStudio / CartoonStudio | SVG, PNG, MP4, overlay frames, storyboard/timeline and source manifest | Media engines own presentation; scientific quantities cannot be warped by cinematic easing without labeling. K4. |

For time-series coupling, define inputs held over `[t_k,t_{k+1})`; receive outputs stamped at actual state time; no reading future values. Record macro-step, substeps, interpolation method, initial values and error. Frame transforms apply to velocities and forces consistently, including rotating reference effects when relevant. AetherGrid co-simulation is not automatically energy-conserving. If convergence/stability not evidenced, warn or reject coupled configuration. In F4 validate fixture compatibility; only mark a named sibling adapter as verified with actual counterpart revision and end-to-end logs.

## 9. Verification, performance, CI and operational delivery

### 9.1 Independent scientific assurance

Maintain a separation between production kernels and test oracles. Analytical oscillator, projectile, collision and two-body derivations may live in `tests/scientific/oracles.py` but must not call the production implementation. For differential tests using SciPy, compare a separately formulated RHS or closed form; comparing two invocations of the same erroneous RHS is not independent. For Pymunk/MuJoCo tests use conservation or isolated analytical mechanics under matched model assumptions; cross-engine contact differences may be genuine model differences. An independent evidence path means a distinct mathematical derivation, implementation or measurement, not different labels for the same calculation. Use high precision (e.g. mpmath as test-only dependency) for small difficult references where closed form is unavailable. Test convergence in the asymptotic regime before using order thresholds. Preserve failing seeds and counterexamples as permanent fixtures.

Mandatory adversarial cases: zero/negative mass, zero dt, underflow/overflow, huge finite input, coincident masses, singular springs, reversed orientation, initial floor crossing, grazing and separating contacts, near-collinear polygon, excessive sweep, rank-deficient constraints, long duration, cancelled worker, snapshot mutation, invalid file hashes, archive traversal, duplicate JSON keys, nonexistent encoder, paths with spaces/Unicode, disconnected network and insufficient disk. Metamorphic checks: Galilean invariance of isolated systems without drag or fixed boundaries; translation/rotation invariance of isotropic isolated forces; body ID permutation; unit conversion; work/dissipation signs; action/reaction; time reversal only for applicable reversible integrators. No global trajectory equality for chaotic systems. No post-hoc relaxation of thresholds: document any scientifically justified replacement in an ADR and obtain explicit authority for hard-contract deviations.

### 9.2 Performance and measurement policy

Reference target: four physical CPU cores, 16 GB RAM, x86-64, SSD, no GPU acceleration. Record actual CPU model, power mode, OS, Python, dependencies, thread count and exact commit. Baseline target workloads below are engineering budgets, not observed measurements or guarantees on every low-power mini PC.

| Workload | Target / measurement |
|---|---|
| Point RK4, 100 independent oscillators, 10,000 ticks | ≤5 s simulation excluding rendering; measure total with persistence separately |
| Direct gravity, 128 bodies, 1,000 Verlet steps | ≤10 s compute; record memory, pair evaluations, error |
| Rigid2D, 100 circles and walls, 2,400 ticks | ≤5 s compute; record contact count, penetration, iterations |
| Desktop replay, 100 bodies, 1080p | ≥30 fps median, p95 frame time ≤50 ms, CPU raster path |
| Plot, 100,000 samples | linked update p95 ≤250 ms; full-resolution analysis unaffected |
| 1080p MP4, 300 frames, scene plus two plots | ≤120 s end-to-end including CPU encoding; record codec and settings |
| Small clean project startup | ≤5 s warm start, report cold start separately |

Benchmark scripts emit JSON and CSV raw times, workload parameters, seed, correctness checks, warm-up, repeats, environment and peak RSS. Use at least 3 warm-ups and 10 measured repetitions for short cases, at least 3 repetitions for expensive video workloads. Report median and dispersion; p95 only with adequate sample count or clearly labeled descriptive sample quantile. Randomize comparator order or alternate paired trials. Compare equivalent work, output and accuracy; include tree construction, data copies, native initialization, synchronization and device transfer where relevant. Report cold/warm, compute-only/end-to-end separately. Do not select only favorable seeds or drop crashes. Performance target miss is reported and investigated; no fabricated data, claims of SOTA or speedups without observations. Resource cap and correctness failures remain hard blockers regardless of throughput.

### 9.3 CI and evidence ledger

Development: run targeted tests by subcampaign (`pytest -m scientific` or explicit paths, `pytest -m adversarial`, focused integration/UI tests) and lint changed code. Keep `ruff check`, `ruff format --check`, type checking of core and schema compatibility in scoped workflow. Final integration: matrix Windows and Ubuntu, Python 3.11 and 3.12; additionally smoke test declared Ubuntu 22.04/24.04 and Windows variants as claimed. CI hosted runner OS is not proof of every end-user desktop variant. Install package from built wheel and run installed CLI outside checkout. Include headless GUI offscreen lane, scientific and adversarial tests, network-denied runtime smoke with OS-level isolation or explicit monitored denial, encoder export and ffprobe, reproducible artifact parsing, dependency/license audit. Pin action SHAs and dependency hashes. Required tests must not be skipped on relevant lanes; optional lanes explicitly separate. Upload logs and small artifacts even when a test fails; keep raw evidence local when CI unavailable. Test timeouts are failure signals, not instructions to weaken gates. Use full matrix once integrated, rerun affected gates after repair, require exact-head final evidence. No automatic merge.

Maintain `docs/evidence/requirements.json` and `gates.json` (ID, requirement, predicate, command, status, candidate SHA, environment, artifact hash, date, limitations, reviewer evidence), `claims.json` (scope and status), `failures.jsonl` (reproducer, expected/observed, invalidated phase, repair and recheck), `campaign-state.json` (campaign, branch/head/parents, predecessor, gate references, unresolved work, next action). Initial entries are OPEN/UNVERIFIED; never prefill VERIFIED. R7 evidence statuses: VERIFIED, PARTIAL, UNVERIFIED, FAILED, N/A with rationale. A hard gate may close only as VERIFIED, genuinely N/A or explicitly accepted deviation. Dependency upgrade or changed solver semantics invalidates dependent evidence. Review independent of producer implementation where possible; same-context review is not an independent executor.

### 9.4 Installation and exact operational paths

Provide `install.ps1` and `install.sh`, idempotent and runnable from repo root or any working directory using script-relative paths. Locate supported Python or emit instructions; create `.venv`; install hashed lock via `python -m pip install --require-hashes -r ...`; install local built wheel or `--no-deps` editable source for dev; run doctor. Verify encoder availability/version and supported codec; give OS-specific instructions for separately supplied FFmpeg/ffprobe and optional path parameter. Do not silently run package managers with elevated privileges, alter global PATH, or download arbitrary executables. `--offline`/`-Offline` requires provided wheelhouse, uses `--no-index --find-links`, refuses missing artifacts and verifies manifest. Include wheel build tooling in offline wheelhouse or prebuilt project wheel; do not trigger build isolation downloads. Platform lock generation and wheelhouse preparation documented, including transitive native runtimes. Uninstall deletes local venv only with explicit request; preserves user projects/runs. Default run workspace user-selected or user data directory, never hidden inside package installation.

```powershell
powershell -ExecutionPolicy Bypass -File .\install.ps1
.\aether.ps1 doctor
.\aether.ps1 gui
.\aether.ps1 run examples\spring.aphys.json --out runs
```

```bash
bash install.sh
./aether.sh doctor
./aether.sh gui
./aether.sh run examples/spring.aphys.json --out runs
```

Implement wrapper executable permission on Linux and preserve CLI exit codes. Build distribution wheel and document Python SDK use. No bundled unknown native binaries. No services to deploy, cloud credentials, database schema server, auth flow or Kubernetes; mark them N/A because no network service exists. Local file security, dependency integrity and resource safety remain applicable.

## 10. Sprint topology and decision rules

Implement A1–A5 first, then B and C as separable work packets, D after B, E after core contracts stabilize, F last. Target first day core + headless labs, second day GUI + exports + release integration; if blocked, preserve verified functionality and exact remaining IDs. Use one integration branch (`feature/aetherphysics-v1` if available) and focused commits; do not overwrite existing unrelated work. For a nonempty target inspect history, README, lockfiles, branches, open PRs and CI before choosing base. GitHub lookup in specification session returned HTTP 404; this does not establish whether repo is absent or access is denied. Do not create or alter repository here. Implementation session must reconcile actual state and authority. If target empty, initialize first commit only when authorized. Never claim CI success from a workflow file or user report without checking exact revision where possible.

Decision rules: native contact engine reuse over custom general solver; raster CPU graphics over mandatory GL; correctness over speed; bounded scope over broad unsupported claims; local file protocol over mandatory sibling process; user-visible approximation labels over cosmetic confidence. For any conflict preserve hard requirements and record earliest invalidated phase. Repeated same-cause failure without changed premise is BLOCKED after three repair attempts, not an endless loop. Next session should consume this document and evidence checkpoint rather than reread irrelevant history.

## Appendix A — Complete AGENTS.md

Copy the following fenced content into repository root `AGENTS.md` during A1 (reconcile existing owner instructions before replacement).

```markdown
# AetherPhysics agent contract

## Authority and scope
Read the Master Implementation Handoff and current repository evidence before modifying anything. Execute only the campaigns authorized by the current user. A–F constitute v1; G–L are later releases. Do not merge, publish, change license, delete history or alter credentials without explicit authorization. Preserve unrelated work and exact numerical contracts.

## Architecture
Python src layout; core and contracts independent of Qt; NumPy/SciPy point backend; Pymunk rigid2d adapter; optional advanced backends behind capability gates. GUI and CLI share SDK/services. Worker owns mutable simulation state, sealed runs immutable. SI internally, explicit frames, finite float64, stable IDs, strict JSON, no pickle or arbitrary eval. No network runtime, paid API, mandatory GPU or Blender.

## Execution
Inspect manifests, branch/head, CI and active evidence. Contract → plan → spec → scaffold → complete file batches → integrate → verify → falsify → selective repair → reverify → package. Implement core before interface. Prefer mature pinned dependencies. For each subcampaign update requirement/test mapping and gate evidence. Never create inert controls, fake implementations or sample-hardcoded outputs. Record assumptions and decisions in ADRs.

## Numerical discipline
Independent analytic or differential oracles, explicit scales and tolerances, fixed tick semantics, solver restrictions, event handling, conservation only where physically applicable. Distinguish point ODEs from contact engine. Record softening, damping, material combining, backend settings and approximation warnings. Reject unsupported models and nonfinite inputs. Do not relax gates to green CI.

## Commands and evidence
Use install.ps1/install.sh and aether.ps1/aether.sh as documented. Run ruff, type checks and focused pytest per change. Final full platform matrix must test installed wheel, headless and GUI, data/graphics/video and offline execution. Record exact commands, outputs, candidate SHA, environment and hashes; missing execution is UNVERIFIED. Preserve counterexamples and failed benchmarks. Performance numbers require raw measurements and equivalent baselines.

## Continuation
Update docs/evidence/campaign-state.json, requirements.json, gates.json, claims.json and failures.jsonl. Reconcile ancestry and stale evidence before resuming. Report completed/partial/failed/blocked IDs, remaining risks, CI and next executable action. Do not claim independent agent execution unless actually available. Do not claim production certification or comparative SOTA without evidence.
```

## Appendix B — Complete CLAUDE.md

```markdown
# Claude / coding-agent project instructions

AGENTS.md and the Master Implementation Handoff are the governing project contracts, subject to current user authority. Read active campaign sections, relevant code and evidence only; do not reread unrelated completed campaigns merely to consume context. Preserve existing behavior and use a compact causal checkpoint.

1. Inspect actual branch/head, uncommitted changes, open PRs, CI and dependency locks. Reconcile divergent history before edits. No force push, secret changes, merge or release without explicit user authority.
2. Select smallest dependency-closed authorized subcampaign. Core-code-first: typed contracts, numerical kernels, tests, service integration, then UI and media. Use mature libraries rather than rewriting engines.
3. Keep units, coordinate conventions, deterministic ordering, force laws, event and energy contracts intact. Reject invalid or unsupported configurations. Use distinct analytic oracles and adversarial fixtures; do not use producer output as its own oracle.
4. Run scoped tests and lint during development. Diagnose failures from logs and reproducers. Repair earliest invalidated phase and rerun affected dependents. Never remove tests, loosen scientific tolerances, fake data, or skip relevant CI to manufacture success.
5. Keep local CPU baseline functional on Windows and Ubuntu; optional acceleration is isolated. No paid API, network runtime, Blender or mandatory GPU. Preserve dependency licenses and provenance; do not assign owner license.
6. On completed integration run full CI matrix once, repair failures and obtain exact-head evidence. Keep implementation and assurance verdicts distinct. Report missing hardware/desktop/CI evidence truthfully.
7. Write a compact checkpoint with completed and open IDs, commit/branch, tests, raw artifacts, blockers, decisions, next step. Do not restart verified work unless its premises changed. Stop at authorized campaign boundary.

Default commands: python -m pytest [scoped paths]; ruff check .; ruff format --check .; project-declared type checker; installed aetherphysics doctor/run/export smoke. Actual commands and paths must match repository manifests. If unavailable, report the missing capability, not a fictional result.
```

## Appendix C — Copy-ready initial implementation prompt

```text
Execute the attached AetherPhysics Master Implementation Handoff end to end.
Activate Trillion Protocol as an enhanced reasoning and verification workflow. Use UCS-Pro R7, Trillion Developer++, Algorithm Foundry, Cognitive Expansion Operator v2.0, OmO Controller, Aether Synthesis, Adversarial Reviewer, Assurance Kernel and any other relevant available skills. Keep R7 contract/verification discipline and other expert roles explicitly separated; do not claim independent runtimes unless available.

Target repository: https://github.com/SaridakisStamatisChristos/AetherPhysics

Inspect the actual repository, branch, dependency manifests, existing implementation and live CI. Read the attached specification in full. Implement Campaigns A–F, all A1–F5, in dependency order, preserving every mathematical, numerical, schema, visualization and operational contract. Follow core-code-first, local-first, CPU-capable delivery on Windows and Ubuntu. Reuse NumPy/SciPy, Pymunk and suitable desktop/export libraries with recorded licenses. No paid APIs, cloud runtime, Blender, mandatory GPU, placeholders, invented benchmarks or weakened gates.

Make reversible engineering decisions autonomously and record assumptions. Run scoped verification while developing; reserve full CI matrix for integrated final candidate. Implement independent scientific oracles and adversarial tests. Repair failures and reverify exact revision. Deliver actual working GUI, CLI, SDK, examples, SVG/PNG/CSV/NPZ/MP4 exports, install scripts, complete README, AGENTS.md and CLAUDE.md, evidence ledger and checkpoint. Use a feature branch and prepare PR as authorized; do not merge without explicit instruction. Do not implement G–L yet. If a capability is unavailable, state the precise blocker and finish unaffected work. Return concise evidence-based status and next action, not speculative readiness.
```

## Appendix D — Copy-ready advanced expansion prompt

```text
Continue AetherPhysics using the attached Master Implementation Handoff, current repository evidence and campaign checkpoint. Activate Trillion Protocol. Use UCS-Pro R7, Trillion Developer++, Algorithm Foundry, Cognitive Expansion Operator v2.0, OmO Controller, Aether Synthesis, Adversarial Reviewer, Assurance Kernel and relevant specialists.

Target repository: https://github.com/SaridakisStamatisChristos/AetherPhysics

Inspect current main/active branches, exact commits, CI and requirements ledger. Verify A–F baseline and close any remaining hard gaps before promoting expansion work. Execute the next authorized campaign(s) from G–L, each of its five subcampaigns end to end, in dependency order. If instructed to complete G–L, implement all 30 expansion subcampaigns. Preserve v1 schemas and behavior via compatible migration, all scientific gates and CPU operation. Optional native/GPU paths must be capability-gated and independently verified before claims. Use real sibling repo contracts for interoperability; do not fabricate them.

Use scoped tests during development, full CI after integration, independent scientific verification, adversarial testing and evidence-based selective repair. Preserve failed experiments and report benchmark losses. Update docs, examples, visuals, SDK, installation, AGENTS.md/CLAUDE.md as needed and causal checkpoint. No placeholders, hidden semantic changes, fabricated results, unsupported certification or unauthorized merge/release. Return exact completed IDs, candidate SHA, CI evidence, remaining blockers and next action.
```

## Appendix E — Specification-session assurance disposition

The document is a design handoff, not a tested repository. R7 contract/specification phases applied; implementation, CI and release gates remain unexecuted by scope. OmO native planning fallback used (no exposed OmO runtime); Trillion, Algorithm Foundry, Cognitive Expansion Operator, Aether Synthesis and assurance methods applied at planning/review boundaries, not claims of independently running specialist agents. Primary library documentation consulted; dependency locks and counterpart interfaces require implementation-time verification. Target repository lookup returned 404; no repository mutation. Numeric thresholds are proposed acceptance contracts, not empirical observations. The owner retains license and merge authority. The deliberately selected planar-first initial scope is the main design decision enabling the two-day sprint without sacrificing honest scientific semantics.
