"""Independent rigid-body acceptance fixtures and supported-scene limits."""
import json
import math

import numpy as np
import pytest

from aetherphysics import Project, simulate
from aetherphysics.analysis import period
from aetherphysics.contracts import SimulationError
from aetherphysics.lab_catalogue import example


def test_oblique_material():
    run = simulate(example("billiards"))
    event = next(json.loads(e) for e in run.events if json.loads(e)["payload"]["first_contact"])
    payload = event["payload"]
    n = np.asarray(payload["normal_a_to_b"])
    tangent = np.array([-n[1], n[0]])
    delta = run.velocity[-1, 1] - run.velocity[-1, 0] - (run.velocity[0, 1] - run.velocity[0, 0])
    assert abs(delta @ tangent) <= 1e-3*1.5
    assert payload["effective_restitution"] == pytest.approx(1.)
    assert payload["effective_friction"] == 0.


def test_rolling_and_sliding():
    r = simulate(example("incline"))
    i = r.config.body_ids.index("disk")
    t = r.time
    mask = (t >= .5) & (t <= 2.)
    tangent = np.array([math.cos(.2), -math.sin(.2)])
    v = r.velocity[:, i] @ tangent
    a = np.polyfit(t[mask], v[mask], 1)[0]
    assert a == pytest.approx(2/3*9.80665*math.sin(.2), rel=.05)
    np.testing.assert_allclose(v[mask], -.4*r.omega[mask,i], rtol=.02, atol=.01)
    r = simulate(example("sliding"))
    i = r.config.body_ids.index("block")
    mask = (r.time >= .25) & (r.time <= 1.25)
    a = np.polyfit(r.time[mask], r.velocity[mask,i,0], 1)[0]
    assert a == pytest.approx(-.2*9.80665, rel=.05)


def test_pendulum_and_stack():
    r = simulate(example("pendulum"))
    expected = 2*math.pi*math.sqrt(1.02/9.80665)
    assert period(r.time,r.position[:,0,0]) == pytest.approx(expected,rel=.01)
    assert r.time[-1] >= 5*expected
    r = simulate(example("stack"))
    assert r.status == "COMPLETED"
    assert float(r.penetration.max()) <= .02
    assert np.linalg.norm(r.velocity[-1], axis=1).max() <= .05


def test_separating_and_thin_wall():
    p = example("collision").model_dump()
    p["bodies"][0]["velocity"] = [-1.,0.]
    p["bodies"][1]["velocity"] = [1.,0.]
    run = simulate(Project.model_validate(p))
    assert not run.events
    p = example("sliding").model_dump()
    p["bodies"][1]["velocity"] = [0.,-1000.]
    with pytest.raises(SimulationError,match="sweep guard"):
        simulate(Project.model_validate(p))


def test_seeded_hundred_bodies():
    p=example("collision").model_dump()
    rng=np.random.default_rng(42)
    prototype=p["bodies"][0]
    p["bodies"]=[]
    for i in range(100):
        body={**prototype, "id":f"b{i:03d}", "position":[float(i%10)*2.,float(i//10)*2.], "velocity":rng.uniform(-.1,.1,2).tolist()}
        p["bodies"].append(body)
    p["solver"].update(steps=2400,sample_stride=24)
    r=simulate(Project.model_validate(p))
    assert r.status=="COMPLETED" and np.isfinite(r.position).all()
