"""Independent analytical and metamorphic acceptance checks."""

import math

import numpy as np
import pytest

from aetherphysics import CancelToken, Project, compare_runs, simulate, sweep_grid
from aetherphysics.analysis import period, summarize_observable
from aetherphysics.contracts import SimulationError
from aetherphysics.core import compile_project
from aetherphysics.lab_catalogue import example
from aetherphysics.mechanics import evaluate, gravity
from aetherphysics.oscillators import chain_modes


@pytest.mark.parametrize("method", ["euler", "semi_implicit", "verlet", "rk4", "DOP853", "RK45"])
def test_constant_velocity(method):
    data = example("spring").model_dump()
    data["forces"] = []
    data["bodies"][0]["velocity"] = [2.0, -3.0]
    data["solver"].update(method=method, dt=0.05, steps=20, sample_stride=1)
    run = simulate(Project.model_validate(data))
    expected = np.array([1.0, 0.0]) + run.time[:, None] * [2.0, -3.0]
    np.testing.assert_allclose(run.position[:, 0], expected, atol=1e-10, rtol=1e-10)


@pytest.mark.parametrize("velocity", [-1.0, 0.0])
def test_initial_floor(velocity):
    data = example("projectile").model_dump()
    data["bodies"][0]["velocity"] = [1.0, velocity]
    run = simulate(Project.model_validate(data))
    assert run.status == "COMPLETED" and run.time[-1] == 0
    assert len(run.events) == 1


def test_ten_periods_and_modes():
    data = example("spring").model_dump()
    data["solver"].update(dt=0.005, steps=7000, sample_stride=4)
    run = simulate(Project.model_validate(data))
    assert abs(period(run.time, run.position[:, 0, 0]) / math.pi - 1) < 0.001
    eig, V, M, _ = chain_modes([1.0, 1.0], [4.0, 4.0, 4.0])
    coeff = V.T @ M @ np.array([1.0, -1.0])
    assert abs(coeff[0] / coeff[1]) < 1e-3
    assert eig[1] == pytest.approx(12)
    eig, _, _, _ = chain_modes([1.0, 1.0], [0.0, 0.0, 0.0])
    assert np.all(eig == 0)
    with pytest.raises(ValueError):
        chain_modes([1.0, 1.0], [1.0, -1.0, 1.0])


def test_damping_pair():
    data = example("coupled").model_dump()
    data["forces"] = [
        {
            "id": "link",
            "type": "spring_pair",
            "body": "a",
            "other": "b",
            "k": 4.0,
            "rest_length": 0.5,
            "damping": 0.8,
        }
    ]
    data["solver"]["method"] = "rk4"
    p = Project.model_validate(data)
    cfg = compile_project(p)
    q = np.array([[1.0, 0.0], [-1.0, 0.0]])
    v = np.array([[1.0, 0.0], [-1.0, 0.0]])
    force, _, _, dissipation = evaluate(p, cfg.index, cfg.mass, q, v, 0.0)
    np.testing.assert_allclose(force.sum(axis=0), [0.0, 0.0], atol=1e-12)
    assert dissipation == pytest.approx(0.8 * 4)


def test_gravity_rotation_and_permutation():
    rng = np.random.default_rng(99)
    q = rng.normal(size=(37, 2))
    m = rng.uniform(0.5, 2.0, 37)
    a = 0.71
    R = np.array([[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]])
    f, u = gravity(q, m, 1.0, 0.04, tile=8)
    rot, ur = gravity(q @ R.T, m, 1.0, 0.04, tile=8)
    np.testing.assert_allclose(rot, f @ R.T, rtol=1e-11, atol=1e-10)
    perm = rng.permutation(len(m))
    fp, up = gravity(q[perm], m[perm], 1.0, 0.04, tile=8)
    np.testing.assert_allclose(fp, f[perm], rtol=1e-11, atol=1e-10)
    assert ur == pytest.approx(u, rel=1e-11)
    assert up == pytest.approx(u, rel=1e-11)


def test_grid_and_cancel():
    p = example("spring")
    grid = {"forces.s1.k": [1.0, 4.0], "bodies.m1.mass": [1.0, 2.0]}
    data = sweep_grid(p, grid, rank="energy.final")
    assert len(data["rows"]) == 4 and len(data["ranking"]) == 4
    assert data["digest"] == sweep_grid(p, grid, rank="energy.final")["digest"]
    with pytest.raises(SimulationError):
        sweep_grid(p, {"forces.s1.k": range(17), "bodies.m1.mass": range(17)})
    token = CancelToken()
    token.cancel()
    assert sweep_grid(p, grid, cancel_token=token)["status"] == "CANCELLED"


def test_observable_rms():
    p = example("spring").model_dump()
    p["solver"].update(method="DOP853", dt=0.02, steps=round(10 * math.pi / 0.02), sample_stride=1)
    r = simulate(Project.model_validate(p))
    result = summarize_observable(r, "m1", "position.x")
    assert result["rms"] == pytest.approx(1 / math.sqrt(2), rel=0.005)
    assert result["period"] == pytest.approx(math.pi, rel=0.005)
    assert compare_runs(r, r)["position_rms"] == 0
