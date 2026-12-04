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

### Observed follow-up

- 176 scoped tests and source quality passed on `40b2a64f` (runs 47328190914, 47328191002).
- Run 47327161819 measured actual 100k Studio plot/seek/render p95 122.230 ms vs 250 ms (hosted, ten trials); rigid 4.484 s median, MP4 50.922 s median. Physical reference host unverified.
- F2: reviewed six separate full-size 1280x720 previews from successful run 47326843191. All scales, units and status readable, no obstructing text overlap. Equal-aspect whitespace is intentional; the collinear coupled spring geometry overlaps by construction. Original PNG hashes follow.

| Plate | Original PNG SHA-256 |
|---|---|
| Binary | `53491daf488ea8b12af566d29052c0350e76715cc25f8f8cb49e84dea82c3be3` |
| Collision | `c3446a3363b7aee9917cffbb4ca3cdff91a456234aab868457305692d3e4956e` |
| Coupled | `a15da3121cd1aa7fe24e723a57ec1a8ac0904944edc487397587d1364705961a` |
| Incline | `294bf0c9692a079513315bb545646492889b8e1989bac5b690ba6ddd795624d2` |
| Projectile | `6aadd1754c4f74ae0a6c1316955670464183a434dcd3a085d256ad51fcb99e40` |
| Spring | `47a3d81eff0a60390df0269b101330fec590491465fb8401c2e1e640e30f7cc9` |

- Native Windows Qt hosted smoke succeeded; native Ubuntu Qt/XCB startup failed in runs 47327451868 and 47328190904. Qt's generic cursor message occurred despite cursor installed. Added full XKB/XCB runtime dependencies and explicit dynamic-linker diagnostic rather than weaken or remove the check. New matrix required. No physical native desktop claim.
- Gate inventory: 24/30 verified; E1–E5 and F5 partial.

- Run 47327452026: all hosted benchmarks passed; sealed/reloaded 100k actual Studio p95 122.867 ms, replay frame p95 18.094 ms, rigid median 4.431 s, MP4 median 51.198 s. Reviewed all ten individual desktop images; stack contact annotations and coincident free-fall vector labels were crowded. Implemented priority-based bounded label placement, background under text, and dotted tangent contact arrows with a legend; new render review required. E3 remains partial.
