import math
from pathlib import Path

import numpy as np
import pytest

from aetherphysics import CancelToken, load_project, load_run, simulate, state_digest
from aetherphysics.contracts import Project, SimulationError, strict_loads
from aetherphysics.core import compile_project
from aetherphysics.storage import seal

ROOT = Path(__file__).resolve().parents[1]


def scene(name="spring"):
    return load_project(ROOT / "examples" / (name + ".aphys.json"))


@pytest.mark.parametrize(
    "method,order", [("euler", 0.8), ("semi_implicit", 0.8), ("verlet", 1.8), ("rk4", 3.6)]
)
def test_convergence(method, order):
    errors = []
    for h in (0.1, 0.05, 0.025):
        x = scene().model_dump()
        x["solver"].update(method=method, dt=h, steps=round(1 / h), sample_stride=1)
        run = simulate(Project.model_validate(x))
        expected = np.array([math.cos(2), -2 * math.sin(2)])
        errors.append(
            np.linalg.norm(np.array([run.position[-1, 0, 0], run.velocity[-1, 0, 0]]) - expected)
        )
    assert math.log2(errors[1] / errors[2]) >= order


def test_free_fall():
    r = simulate(scene("free-fall"))
    assert r.status == "COMPLETED"
    np.testing.assert_allclose(
        r.position[:, 0, 1], 20 - 0.5 * 9.80665 * r.time**2, rtol=1e-10, atol=1e-10
    )
    np.testing.assert_allclose(r.velocity[:, 0, 1], -9.80665 * r.time, rtol=1e-10, atol=1e-10)
    assert r.time[-1] == 1.0


def test_immutable_and_cancel():
    s = scene()
    cfg = compile_project(s)
    s.bodies[0].position[0] = 9.0
    assert cfg.initial[0, 0, 0] == 1.0
    with pytest.raises(ValueError):
        cfg.initial.setflags(write=True)
    token = CancelToken()
    token.cancel()
    r = simulate(s, cancel_token=token)
    assert r.status == "CANCELLED" and len(r.time) == 1


def test_seal(tmp_path):
    r = simulate(scene())
    path = seal(r, tmp_path)
    assert state_digest(load_run(path)) == state_digest(r)
    (path / "trajectory.npz").write_bytes(b"tampered")
    with pytest.raises(SimulationError):
        load_run(path)


@pytest.mark.parametrize("raw", ['{"x":1,"x":2}', '{"x":NaN}', '{"x":Infinity}'])
def test_json(raw):
    with pytest.raises(ValueError):
        strict_loads(raw)


@pytest.mark.parametrize(
    "field,value",
    [
        ("mass", 0.0),
        ("mass", -1.0),
        ("mass", float("inf")),
        ("position", [1.0]),
        ("velocity", [0.0, float("nan")]),
        ("kind", "static"),
        ("id", "../bad"),
    ],
)
def test_bad_body(field, value):
    x = scene().model_dump()
    x["bodies"][0][field] = value
    with pytest.raises(ValueError):
        Project.model_validate(x)


def test_verlet_drag():
    x = scene().model_dump()
    x["forces"].append({"id": "drag", "type": "linear_drag", "body": "m1", "c": 0.5})
    with pytest.raises(ValueError):
        Project.model_validate(x)
