"""Remaining analytic contracts, independent of production integration code."""

import json
import math
from pathlib import Path

import numpy as np
import pytest

from aetherphysics import Project, analyze, simulate
from aetherphysics.analysis import convergence, period
from aetherphysics.contracts import SimulationError, canonical
from aetherphysics.core import compile_project
from aetherphysics.lab_catalogue import example
from aetherphysics.mechanics import compile_evaluator, evaluate
from aetherphysics.migration import migrate_project, steps_for_duration


def test_schema_and_migration(tmp_path):
    path = Path(__file__).resolve().parents[1] / "schemas" / "project-v1.json"
    assert json.loads(path.read_text(encoding="utf-8")) == Project.model_json_schema()
    source = tmp_path / "source.json"
    destination = tmp_path / "normalized.json"
    source.write_text(example("spring").model_dump_json(indent=2), encoding="utf-8")
    raw = source.read_bytes()
    report = migrate_project(source, destination)
    assert source.read_bytes() == raw and not report["changed_source"]
    assert destination.read_bytes() == canonical(example("spring"))
    with pytest.raises(SimulationError):
        migrate_project(source, destination)
    with pytest.raises(SimulationError):
        migrate_project(source, source)
    assert steps_for_duration("0.3", "0.1") == 3
    with pytest.raises(SimulationError):
        steps_for_duration("0.31", "0.1")


def test_compiled_independent_springs():
    p = example("coupled").model_dump()
    p["forces"] = [f for f in p["forces"] if f["type"] == "spring_anchor"]
    project = Project.model_validate(p)
    cfg = compile_project(project)
    optimized = compile_evaluator(project, cfg.index, cfg.mass)
    rng = np.random.default_rng(42)
    for _ in range(100):
        q = rng.normal(size=(2, 2))
        v = rng.normal(size=(2, 2))
        reference = evaluate(project, cfg.index, cfg.mass, q, v, 0)
        got = optimized(q, v, 0)
        np.testing.assert_allclose(got[0], reference[0], atol=1e-12, rtol=1e-12)
        np.testing.assert_allclose(got[1:], reference[1:], atol=1e-12, rtol=1e-12)


def test_constant_acceleration_oracles():
    for method in ("verlet", "rk4", "DOP853", "RK45"):
        p = example("free-fall").model_dump()
        p["solver"]["method"] = method
        run = simulate(Project.model_validate(p))
        np.testing.assert_allclose(
            run.position[:, 0, 1], 20 - 0.5 * 9.80665 * run.time**2, atol=1e-10, rtol=1e-10
        )
    p = example("free-fall").model_dump()
    p["solver"]["method"] = "euler"
    run = simulate(Project.model_validate(p))
    h = p["solver"]["dt"]
    expected = 20 - 0.5 * 9.80665 * (run.time**2 - h * run.time)
    np.testing.assert_allclose(run.position[:, 0, 1], expected, atol=1e-10, rtol=1e-10)


def test_orbital_period_and_three_body():
    p = example("ellipse").model_dump()
    p["solver"].update(steps=round(8 * math.pi / 0.005), sample_stride=5)
    r = simulate(Project.model_validate(p))
    relative = r.position[:, 1] - r.position[:, 0]
    assert period(r.time, relative[:, 1]) == pytest.approx(2 * math.pi, rel=0.002)
    p = example("three-body").model_dump()
    p["solver"].update(method="rk4", dt=0.02, steps=100)
    result = convergence(Project.model_validate(p))
    assert result["observed_self_convergence_order"] >= 3.6


def test_adaptive_diagnostics():
    p = example("projectile").model_dump()
    p["solver"].update(position_atol=1e-11, velocity_atol=1e-10, work_atol=1e-9)
    r = simulate(Project.model_validate(p))
    d = analyze(r, ["solver"])["solver"]
    assert d["rhs_evaluations"] > 0 and d["segments"] > 0
    assert d["atol_work"] == 1e-9
    assert r.time[-1] == pytest.approx(2 * math.sqrt(50) / 9.80665, abs=1e-7)


def test_impact_impulse():
    r = simulate(example("collision"))
    event = next(json.loads(e) for e in r.events if json.loads(e)["payload"]["first_contact"])
    assert event["payload"]["normal_impulse_magnitude"] == pytest.approx(3.0, rel=0.02)


def test_slide_limit():
    p = example("collision").model_dump()
    p["bodies"] = p["bodies"][:1]
    p["bodies"][0].update(position=[0.75, 0.0], velocity=[0.2, 0.0])
    p["constraints"] = [
        {
            "id": "slide",
            "type": "slide",
            "body": "a",
            "anchor": [0.0, 0.0],
            "other_anchor": [0.0, 0.0],
            "minimum": 0.5,
            "maximum": 1.0,
        }
    ]
    r = simulate(Project.model_validate(p))
    assert r.status == "COMPLETED"
    assert r.constraint_error.max() <= 0.005
