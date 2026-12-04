# Guided experiments
1. Open the desktop with `aetherphysics gui`. Select a laboratory from the gallery; previews depict actual initial geometry.
2. Select a body or force, edit its typed values, and press F5. Invalid references and numbers are rejected by the shared model.
3. Inspect the trace and scrub the timeline. Contact markers display per-step impulses, not continuous forces; arrows indicate direction, not calibrated force magnitude. COM is a cross marker.
4. For a spring, compare the measured period with the applicable analytic prediction. Select a different trace to inspect position, velocity, acceleration, angular motion or impulse history.
5. Press Ctrl+E and select SVG/PNG plus a scientific view, or MP4 for a local video. Choose a destination that does not already exist. For headless automation use the same SDK and CLI.
6. Run two compatible experiments and Compare, or sweep a scalar parameter. The Python SDK also supports a Cartesian grid of up to 256 experiments.
