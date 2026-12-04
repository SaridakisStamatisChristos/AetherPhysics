# Acceptance checkpoint

Development candidate. 23/30 original acceptance predicates evidenced on tested
revisions; seven remain partial. No hard thresholds changed. Do not merge or
tag without authorization.

## Observed evidence

- [175 regression tests and installed GUI smoke](https://github.com/SaridakisStamatisChristos/AetherPhysics/actions/runs/47326843152) on 875a25a1.
- [176 regression tests](https://github.com/SaridakisStamatisChristos/AetherPhysics/actions/runs/47327161956) on 0d00a8f2, including explicit 100k sample budget.
- [Six successful Windows/Ubuntu lanes](https://github.com/SaridakisStamatisChristos/AetherPhysics/actions/runs/47326600399) on 0788bff4.
- [Formatting/schema/mypy diagnostic](https://github.com/SaridakisStamatisChristos/AetherPhysics/actions/runs/47327451894) on 5ba6335b after candidate formatting.
- [Ten desktop and six plate contact-sheet previews](https://github.com/SaridakisStamatisChristos/AetherPhysics/actions/runs/47321175093) reviewed on 89f4375f.

See [gate ledger](evidence/gates.json) for unchanged predicates and raw evidence.
A1–D5, F1, F3 and F4 have observed closure evidence; final integrated candidate
CI remains necessary.

## Remaining acceptance

- E1: actual Windows/Ubuntu human-operated desktop, exact-head native Qt startup.
- E2: physical reference-host cancellation timing.
- E3: latest full-resolution screenshot review and glyph regression.
- E4: actual 100k linked Studio benchmark and physical reference-host p95.
- E5: human accessibility and intentional-action review.
- F2: full-resolution scientific plate review.
- F5: exact-head CI, final evidence consolidation and authorization.

Use [native desktop acceptance](native-desktop-acceptance.md) to collect native
measurements and reviewer observations. Hosted CI and Xvfb are not a physical
reference machine. Benchmark misses must be reported, not silently waived.
G–L are excluded. Application license remains owner-selected.


Follow-up: F2 verified by full-resolution model review of six scientific plates (run 47326843191). E4 hosted actual 100k Studio benchmark passed (122.230 ms p95, run 47327161819); reference host remains unverified. Native Linux Qt dependency check failed on previous candidate; remediation and rerun required. Current inventory: 24/30 verified, E1–E5 and F5 partial. See `docs/evidence/gates.json` for authoritative state.
