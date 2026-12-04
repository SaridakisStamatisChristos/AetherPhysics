# SOTA Codebase Auditor — delta and release-candidate audit
Audited commit: 759c65113307e52a8f0826d4de6172793822131e. Goal: local-first CPU planar scientific workstation A–F, not SaaS, enterprise, real-time safety-critical control or broader comparative SOTA. Applicability: numerical correctness, immutable samples, recovery, untrusted files, bounded work, SDK/CLI/Qt parity, package portability and honest measurement. Auth, multi-tenancy and cloud infrastructure not applicable.
## Baseline
All five workflows green; six supported platform lanes passed (47316707935), assurance passed (47316707799), 133-test suite and static checks passed. M3/E3 for baseline mechanics and packaging; M2/E2 for failure-path boundaries identified below. SOTA code quality NO (material avoidable defects); local release FAIL against original hard predicates; production-proven UNVERIFIED; commercial UNVERIFIED (owner license unassigned); enterprise N/A for requested scope; comparative SOTA UNVERIFIED. No average overrides a blocker.
## Findings and R7 handoff
| ID | Severity | Concrete violation | Repair / independent regression |
|---|---|---|---|
| S01 | High | adaptive floor event appended after journal sample; first/terminal event can be lost when recovering checkpoint | emit event before final sample and persist event-only checkpoint; verify killed/recovered event prefix |
| S02 | High | journal failure during append can retry a partially written chunk/events on finish; sealed run can include nonfinite rigid diagnostics | poison failed writer, validate before append, preserve committed prefix |
| S03 | High | load_run verifies hashes but does not validate scientific horizon/status, manifest metadata, event grammar or initial state; crafted recomputed hashes can represent impossible records | validate schema, time, metadata and event invariants independently; reject malicious object arrays even with correct file hash |
| S04 | High | imported/rebundled record reseals provenance using current host instead of original source host | preserve producer provenance on load and subsequent seal; validate interchange provenance |
| S05 | Medium | sweep-grid CLI missing --out argument; public iterable cap applied after unbounded list materialization | bounded consumption and installed CLI coverage |
| S06 | Medium | run comparison allocates union-grid × all bodies twice; observable phase evidence missing | bounded sample blocks and time-weighted phase fit with resolution and quality checks |
| S07 | Medium | zero gravity, unsuccessful adaptive solver, box inertia, contradictory joints, impact refinement and independent memory measurement acceptance not covered | targeted adversarial and analytic tests |
| S08 | Medium | dimensionless contact metrics labeled m; spring-lab template ID not used for prediction; partial status in UI and physical desktop review not proven | correct units and template dispatch; retain native review gap |
## Boundaries
Hashes detect corruption and inconsistency, not authenticity from an untrusted author. No arbitrary code execution or network runtime is required. No claim of external desktop verification or cross-platform exact floating-point identity. All original gates remain normative. R7 repair invalidates generation/integration and dependent verification for affected paths; do not merge without approval.
