# Native desktop acceptance (E1–E5, F2, F5)

This is the remaining reference-machine protocol, not a certificate. Do not set
QT_QPA_PLATFORM=offscreen. Run on a logged-in Windows or Ubuntu x86-64 desktop
with a 4-physical-core CPU, 16 GB RAM, and SSD; record actual hardware, OS,
display scale, power mode, Qt platform, Python and exact source revision.
If hardware differs, retain the observed results without claiming equivalence.

1. Install using the platform script; launch the installed aetherphysics gui.
   At 1024×768 and 1920×1080, check that transport, tree, inspector, plot and
   timeline are accessible. Tab through controls; record inaccessible controls.
2. Select the spring from the gallery; change mass to 2; run; read period;
   export a plot. Record individual intentional UI actions (maximum eight),
   measured period and expected 2π√(2/4) seconds. Record an uninterrupted screen
   capture. Repeat projectile and collision workflows, including timeline seeks.
3. Add a point, select the original spring mass, delete, choose No and verify no
   change; delete and choose Yes, check linked spring is removed; undo.
4. Run the fixed-step million-tick scene with sample_stride=1000; pause, step
   and cancel. Record wall time from cancel to worker completion, with target
   ≤1 s. Close during a separate run and verify the partial manifest and no
   orphan worker. Run the documented benchmark script on this same machine;
   inspect the 100k linked-plot p95 (≤250 ms). Preserve raw CSV/JSON.
5. Run scripts/release_evidence.py from the installed environment, with the
   real Qt platform. Review all ten desktop screenshots and all six plates at
   full size for clipping, scale, legibility, contrast and non-color state cues.
   Preserve individual PNGs, not just contact sheets. Record PASS/FAIL and
   concrete defects per file; do not mark a gate passed if review was not done.
6. Attach actual raw evidence, screenshot hashes, exact commit and reviewer
   observations to docs/evidence. No application license or merge is implied.

Hosted CI, Xvfb and Qt offscreen are valuable automated evidence, but are not
a physical-reference-host or logged-in desktop observation. Native desktop
claims stay explicitly unverified until actual evidence is supplied.

For a machine-readable run, execute `python scripts/native_acceptance.py --out native-evidence` from the installed environment, with the candidate SHA in AETHER_CANDIDATE_SHA. It refuses offscreen/minimal Qt. The script records raw cancellation timings and screenshots, runs the benchmark suite, and does not infer physical reference equivalence or human approval. `aetherphysics gui spring.json --smoke` is a finite installed-entrypoint startup check; it is not a human interaction test.

The release workflow also exercises Qt's native Windows platform plugin and Linux XCB via Xvfb using the finite installed CLI smoke command. This is native-backend startup evidence, not human interaction, native accessibility certification, or a physical-machine performance result.
