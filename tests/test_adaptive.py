import math

import numpy as np
import pytest

from aetherphysics import Project, analyze, simulate
from aetherphysics.oscillators import chain_modes, free_oscillator


def oscillator(c=0.0, k=4.0, steps=4000):
    return Project.model_validate(
        {
            "project_id": "osc",
            "title": "Oscillator",
            "world": {"gravity": [0, 0]},
            "bodies": [
                {
                    "id": "a",
                    "kind": "point",
                    "mass": 1.0,
                    "position": [1.0, 0.0],
                    "velocity": [0.0, 0.0],
                }
            ],
            "forces": [
                {
                    "id": "s",
                    "type": "spring_anchor",
                    "body": "a",
                    "anchor": [0.0, 0.0],
                    "k": k,
                    "rest_length": 0.0,
                    "damping": c,
                }
            ],
            "solver": {"method": "DOP853", "dt": 0.01, "steps": steps, "sample_stride": 4},
        }
    )


@pytest.mark.parametrize("c", [0.0, 1.0, 4.0, 8.0])
def test_damping(c):
    r = simulate(oscillator(c, steps=400))
    assert r.status == "COMPLETED"
    np.testing.assert_allclose(
        r.position[:, 0, 0], free_oscillator(r.time, 1.0, 4.0, c, 1.0, 0.0), atol=1e-8, rtol=1e-8
    )


def test_projectile():
    x = oscillator(steps=300).model_dump()
    x["forces"] = []
    x["world"].update(gravity=[0.0, -9.80665], floor=0.0)
    x["bodies"][0].update(position=[0.0, 0.0], velocity=[10 / math.sqrt(2)] * 2)
    r = simulate(Project.model_validate(x))
    assert r.status == "COMPLETED"
    assert abs(r.time[-1] - 2 * 10 / math.sqrt(2) / 9.80665) < 1e-7
    assert abs(r.position[-1, 0, 0] - 100 / 9.80665) / (100 / 9.80665) < 1e-5
    assert len(r.events) == 1


def test_terminal_drag():
    x = oscillator(steps=500).model_dump()
    x["world"]["gravity"] = [0.0, -9.80665]
    x["forces"] = [{"id": "drag", "type": "linear_drag", "body": "a", "c": 1.0}]
    r = simulate(Project.model_validate(x))
    assert abs(r.velocity[-1, 0, 1] + 9.80665) / 9.80665 < 0.01
    balance = analyze(r, ["work"])["work"]["residual"]
    assert abs(balance) / max(1.0, abs(r.energy[0]), abs(r.energy[-1])) < 1e-3


def test_modes():
    values, V, M, K = chain_modes([1.0, 1.0], [4.0, 4.0, 4.0])
    np.testing.assert_allclose(values, [4.0, 12.0], rtol=1e-10)
    np.testing.assert_allclose(V.T @ M @ V, np.eye(2), atol=1e-10)
    np.testing.assert_allclose(K @ V, M @ V @ np.diag(values), atol=1e-10)
