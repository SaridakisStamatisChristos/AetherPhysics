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
