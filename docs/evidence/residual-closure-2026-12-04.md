# Residual R7 closure

The previous ledger was 21/30. F1 and F4 now have observed closure evidence.
At 0d00a8f2, 176 regression tests passed ([run](https://github.com/SaridakisStamatisChristos/AetherPhysics/actions/runs/47327161956)).
At 0788bff4, all six platform lanes passed ([matrix](https://github.com/SaridakisStamatisChristos/AetherPhysics/actions/runs/47326600399)).
The exact formatting diagnostic on 5ba6335b passed Ruff and mypy after
formatting ([run](https://github.com/SaridakisStamatisChristos/AetherPhysics/actions/runs/47327451894)); the formatter output was applied
without changing predicates. Final exact-head checks must be observed.

E4 uncovered a genuine contradiction: 10,000 saved samples were a hard cap,
while the handoff specifies a 10,000 default and a 100,000-sample plot workload.
An optional saved_sample_limit permits a maximum of 100,000, preserving
default canonical bytes and the 2 GiB estimated-allocation check. The benchmark
now seals/reloads a real 100,000-sample simulation and exercises Studio's actual
plot, cursor, timeline and canvas. The 250 ms budget uses descriptive p95
rather than the median; the desktop replay budget also checks p95 ≤50 ms.

The previous successful assurance contact sheets were actually reviewed:
binary, collision, coupled, free-fall, incline, pendulum, projectile, spring,
stack, three-body desktop views; binary, collision, coupled, incline, projectile
and spring scientific plates. Geometry, plot axes and overall layout visible;
tiny text and crowded stack/contact labels cannot be conclusively judged at
contact-sheet resolution. Full-size original-resolution previews and original
PNG artifact hashes are now emitted by CI, pending review. Force and velocity
glyphs and dashed force arrows distinguish vector classes without hue alone.

No human-operated native desktop, specified physical machine, owner license,
external sibling integration, or comparative SOTA claim is inferred. Native
collector is executable but has not been run on the specified physical host.
