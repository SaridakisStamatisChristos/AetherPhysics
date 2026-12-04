"""Observable predicates for every installed lab, independently derived from its idealization."""

import math

import numpy as np
import pytest

from aetherphysics import analyze, simulate
from aetherphysics.analysis import orbital_elements, period
from aetherphysics.lab_catalogue import catalogue, example


@pytest.mark.parametrize("name", [row["id"] for row in catalogue()])
def test_named_lab_oracle(name):
    r = simulate(example(name))
    assert r.status == "COMPLETED"
    t = r.time
    x = r.position[:, 0, 0]
    if name == "free-fall":
        np.testing.assert_allclose(
            r.position[:, 0, 1], 20 - 0.5 * 9.80665 * t * t, rtol=1e-10, atol=1e-10
        )
    elif name == "spring":
        assert period(t, x) == pytest.approx(math.pi, rel=0.001)
    elif name == "projectile":
        assert r.position[-1, 0, 0] == pytest.approx(100 / 9.80665, rel=1e-5)
    elif name == "projectile-drag":
        vx = 10 / math.sqrt(2)
        np.testing.assert_allclose(x, 2 * vx * (1 - np.exp(-0.5 * t)), rtol=1e-8, atol=1e-8)
        assert r.position[-1, 0, 0] < 100 / 9.80665
    elif name == "damped":
        assert np.max(np.diff(r.energy)) <= 1e-8
        assert abs(analyze(r, ["work"])["work"]["residual"]) < 1e-3
    elif name == "driven":
        assert abs(analyze(r, ["work"])["work"]["residual"]) < 0.001 * max(
            1.0, abs(r.external_work[-1])
        )
    elif name == "coupled":
        np.testing.assert_allclose(x, np.cos(math.sqrt(12) * t), rtol=0.0, atol=0.002)
        assert np.max(np.abs(r.position[:, 0] + r.position[:, 1])) < 1e-10
    elif name == "collision":
        np.testing.assert_allclose(r.velocity[-1, :, 0], [-1.5, 1.5], atol=0.03)
    elif name == "billiards":
        np.testing.assert_allclose(r.momentum[-1], r.momentum[0], atol=1e-6)
        assert r.energy[-1] == pytest.approx(r.energy[0], rel=0.03)
    elif name == "stack":
        assert r.penetration.max() <= 0.02 and np.linalg.norm(r.velocity[-1], axis=1).max() <= 0.05
    elif name == "pendulum":
        assert period(t, x) == pytest.approx(2 * math.pi * math.sqrt(1.02 / 9.80665), rel=0.01)
    elif name == "incline":
        i = r.config.body_ids.index("disk")
        mask = (t >= 0.5) & (t <= 2.0)
        v = r.velocity[:, i] @ np.array([math.cos(0.2), -math.sin(0.2)])
        assert np.polyfit(t[mask], v[mask], 1)[0] == pytest.approx(
            2 / 3 * 9.80665 * math.sin(0.2), rel=0.05
        )
    elif name == "binary":
        assert (
            np.max(np.abs(np.linalg.norm(r.position[:, 1] - r.position[:, 0], axis=1) - 1)) <= 0.001
        )
    elif name == "ellipse":
        orbit = orbital_elements(r)
        assert orbit["period"] == pytest.approx(2 * math.pi, rel=0.002)
        assert orbit["eccentricity"] == pytest.approx(0.4, abs=0.002)
    elif name == "three-body":
        assert np.max(np.abs(r.momentum)) < 1e-8
        assert np.max(np.abs(r.position.mean(axis=1))) < 1e-8
    elif name == "two-link":
        assert np.max(r.constraint_error) < 0.02
    elif name == "cradle":
        assert np.max(r.constraint_error) < 0.01
        assert np.max(np.abs(r.position[:, 4, 0] - 1.6)) > 0.05
    elif name == "sliding":
        i = r.config.body_ids.index("block")
        mask = (t >= 0.25) & (t <= 1.25)
        assert np.polyfit(t[mask], r.velocity[mask, i, 0], 1)[0] == pytest.approx(
            -0.2 * 9.80665, rel=0.05
        )
    else:
        pytest.fail("No independent predicate for " + name)
