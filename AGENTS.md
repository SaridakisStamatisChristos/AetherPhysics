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
