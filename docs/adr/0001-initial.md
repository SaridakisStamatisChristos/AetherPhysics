# Initial decisions
- Empty repository initialized with one README-only commit as prerequisite for feature PR. No application license inferred.
- Pydantic v2 is the project model authority; NumPy/SciPy for point mechanics; Pymunk for contact; Qt raster desktop. Keep optional imports isolated.
- Development dependency ranges precede verified platform wheel locks; A1 remains open until actual lock and install evidence.
- Direct git network unavailable in sandbox; GitHub connector can inspect/write repository and CI can verify Python 3.11/3.12. Same-context skill roles are not independent processes.
- Initial branch scope A–F only. G–L remain in normative handoff.
