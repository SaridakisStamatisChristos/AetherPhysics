import numpy as np
import pytest

from aetherphysics import Project, load_run, simulate, state_digest
from aetherphysics.contracts import SimulationError
from aetherphysics.storage import seal


def body(id, x, v, m=1.0, e=1.0):
    return {
        "id": id,
        "kind": "dynamic",
        "mass": m,
        "position": [x, 0.0],
        "velocity": [v, 0.0],
        "angle": 0.0,
        "angular_velocity": 0.0,
        "geometry": {"type": "circle", "radius": 0.5},
        "material": {"restitution": e, "friction": 0.0},
    }


def project(bodies, steps=2000, dt=0.001):
    return {
        "project_id": "rigid",
        "title": "Rigid",
        "backend": "rigid2d",
        "world": {"gravity": [0.0, 0.0]},
        "bodies": bodies,
        "solver": {
            "method": "rigid",
            "dt": dt,
            "steps": steps,
            "sample_stride": 10,
            "iterations": 30,
        },
    }


@pytest.mark.parametrize("e", [1.0, 0.5, 0.0])
def test_headon(e, tmp_path):
    p = Project.model_validate(
        project([body("a", -1.0, 1.0, 1.0, e), body("b", 1.0, -1.0, 2.0, 1.0)])
    )
    r = simulate(p)
    assert r.status == "COMPLETED"
    va = (-1.0 - 4 * e) / 3
    vb = (-1.0 + 2 * e) / 3
    np.testing.assert_allclose(r.velocity[-1, :, 0], [va, vb], atol=0.02)
    np.testing.assert_allclose(r.momentum[-1], r.momentum[0], atol=1e-6)
    assert abs((r.energy[0] - r.energy[-1]) - (4 / 3) * (1 - e * e)) < 0.045
    assert len(r.events) > 0
    assert state_digest(r) == state_digest(simulate(p))
    assert state_digest(r) == state_digest(load_run(seal(r, tmp_path)))


def test_rotation_and_offset_force():
    x = project([body("a", 0.0, 0.0)], steps=1000)
    x["bodies"][0]["angular_velocity"] = 1.0
    r = simulate(Project.model_validate(x))
    np.testing.assert_allclose(r.angle[:, 0], r.time, atol=1e-8)
    x["bodies"][0]["angular_velocity"] = 0.0
    x["solver"].update(steps=1, sample_stride=1, dt=1e-5)
    x["forces"] = [
        {"id": "f", "type": "constant", "body": "a", "vector": [0.0, 1.0], "point": [0.25, 0.0]}
    ]
    r = simulate(Project.model_validate(x))
    assert abs(r.omega[-1, 0] / 1e-5 - 2.0) < 1e-6


def test_sweep_guard():
    with pytest.raises(SimulationError, match="sweep guard"):
        simulate(Project.model_validate(project([body("a", -1.0, 1000.0)])))


def test_pin():
    x = project([body("a", 1.0, 0.0)], steps=3000)
    x["world"]["gravity"] = [0.0, -9.80665]
    x["constraints"] = [
        {
            "id": "j",
            "type": "pin",
            "body": "a",
            "anchor": [0.0, 0.0],
            "other_anchor": [0.0, 0.0],
            "distance": 1.0,
        }
    ]
    r = simulate(Project.model_validate(x))
    assert r.status == "COMPLETED"
    assert np.max(r.constraint_error) < 0.01
