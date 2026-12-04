"""Original acceptance predicates absent from the previous test suite."""

import json
import math
import tracemalloc
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from aetherphysics import CancelToken, Project, analyze, simulate, state_digest, sweep
from aetherphysics.contracts import SimulationError
from aetherphysics.lab_catalogue import example
from aetherphysics.mechanics import gravity
from aetherphysics.scene_render import bounds, minmax_envelope


@pytest.mark.parametrize("speed", [-3.0, 3.0])
def test_zero_gravity_drag(speed):
    p = example("projectile-drag").model_dump()
    p["world"] = {"gravity": [0.0, 0.0]}
    p["bodies"][0]["velocity"] = [speed, 0.0]
    p["solver"].update(steps=500, sample_stride=10)
    r = simulate(Project.model_validate(p))
    np.testing.assert_allclose(
        r.velocity[:, 0, 0], speed * np.exp(-0.5 * r.time), rtol=1e-8, atol=1e-10
    )
    np.testing.assert_allclose(
        r.position[:, 0, 0], 2 * speed * (1 - np.exp(-0.5 * r.time)), rtol=1e-8, atol=1e-10
    )
    assert np.all(np.diff(r.dissipation) >= 0)


def test_adaptive_failure_and_cancel(monkeypatch):
    from aetherphysics import adaptive

    p = example("projectile")
    original = adaptive.solve_ivp

    def failure(*args, **kwargs):
        return SimpleNamespace(
            nfev=1, t=np.array([0.0]), success=False, sol=None, message="injected failure"
        )

    monkeypatch.setattr(adaptive, "solve_ivp", failure)
    r = simulate(p)
    assert r.status == "FAILED" and len(r.time) == 1 and "injected failure" in r.reason
    monkeypatch.setattr(adaptive, "solve_ivp", original)
    p = example("damped")
    token = CancelToken()
    r = simulate(p, cancel_token=token, on_progress=lambda *args: token.cancel())
    assert r.status == "CANCELLED" and 0 < r.time[-1] < p.solver.steps * p.solver.dt
    assert r.solver_diagnostics["segments"] == 1


def test_adaptive_crossing_resolution():
    p = example("projectile").model_dump()
    expected = 2 * 10 / math.sqrt(2) / 9.80665
    for dt in (0.1, 0.01, 0.001):
        p["solver"].update(dt=dt, steps=round(2 / dt), sample_stride=7)
        r = simulate(Project.model_validate(p))
        assert abs(r.time[-1] - expected) < 1e-7
        assert np.all(r.time <= r.time[-1])
        assert r.solver_diagnostics["accepted_steps"] >= math.ceil(r.time[-1] / dt) - 1


def test_independent_box_inertia_and_joint_rejection():
    p = example("collision").model_dump()
    p["bodies"] = p["bodies"][:1]
    b = p["bodies"][0]
    b.update(
        position=[0.0, 0.0],
        velocity=[0.0, 0.0],
        mass=3.0,
        geometry={
            "type": "polygon",
            "vertices": [[-1.0, -0.5], [1.0, -0.5], [1.0, 0.5], [-1.0, 0.5]],
        },
    )
    p["forces"] = [
        {"id": "torque", "type": "constant", "body": "a", "vector": [0.0, 2.0], "point": [1.0, 0.0]}
    ]
    p["solver"].update(dt=0.00001, steps=1, sample_stride=1)
    r = simulate(Project.model_validate(p))
    assert r.omega[-1, 0] / p["solver"]["dt"] == pytest.approx(2 / (3 * (4 + 1) / 12), rel=1e-6)
    b["geometry"] = {"type": "circle", "radius": 0.0}
    with pytest.raises(ValueError):
        Project.model_validate(p)
    q = example("pendulum").model_dump()
    q["constraints"][0]["other_anchor"] = [3.0, 0.0]
    with pytest.raises(SimulationError, match="inconsistent initial joint"):
        simulate(Project.model_validate(q))


def test_impact_refinement():
    p = example("collision").model_dump()
    expected = np.array([-1.5, 1.5])
    errors = []
    for h in (0.001, 0.0005):
        p["solver"].update(dt=h, steps=round(2.4 / h), sample_stride=20)
        r = simulate(Project.model_validate(p))
        errors.append(np.max(np.abs(r.velocity[-1, :, 0] - expected)))
    assert errors[1] <= errors[0] + 1e-8
    assert errors[1] <= 0.02 * 1.5


def test_gravity_peak_memory():
    rng = np.random.default_rng(42)
    q = rng.normal(size=(2000, 2))
    m = np.ones(2000)
    tracemalloc.start()
    try:
        # Positive control: tracing must see a known NumPy allocation.
        control = np.empty((1024, 1024), dtype=float)
        assert tracemalloc.get_traced_memory()[1] >= control.nbytes
        del control
        tracemalloc.reset_peak()
        baseline = tracemalloc.get_traced_memory()[0]
        f, u = gravity(q, m, 1.0, 0.05, tile=64)
        peak = tracemalloc.get_traced_memory()[1] - baseline
        assert peak < 8 * 1024**2
        assert np.isfinite(f).all() and np.isfinite(u)
        print("AETHER_GRAVITY_PEAK_BYTES=" + str(peak))
    finally:
        tracemalloc.stop()


def test_cancelled_sweep_committed_prefix(tmp_path, monkeypatch):
    from aetherphysics import experiments

    token = CancelToken()
    original = experiments.simulate

    def cancel_after_first(*args, **kwargs):
        r = original(*args, **kwargs)
        token.cancel()
        return r

    monkeypatch.setattr(experiments, "simulate", cancel_after_first)
    s = sweep(example("spring"), "forces.s1.k", [4.0, 9.0, 16.0], tmp_path, token)
    assert s["status"] == "CANCELLED" and len(s["rows"]) == 1
    root = Path(s["path"])
    assert json.loads((root / "summary.json").read_text())["digest"] == s["digest"]
    assert (root / s["runs"][0]["path"] / "manifest.json").is_file()


def test_swept_geometry_bounds_and_decimation():
    p = example("collision")
    r = simulate(p)
    center, span = bounds(p, r.position[0], r.angle[0], r.position)
    for i, b in enumerate(sorted(p.bodies, key=lambda x: x.id)):
        radius = b.geometry.radius
        assert np.all(r.position[:, i] - radius >= center - span / 2)
        assert np.all(r.position[:, i] + radius <= center + span / 2)
    before = state_digest(r)
    metrics = analyze(r)
    minmax_envelope(r.time, r.energy, 12)
    assert metrics == analyze(r) and before == state_digest(r)
