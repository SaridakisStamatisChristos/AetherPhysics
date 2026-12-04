import numpy as np
import pytest

from aetherphysics import Metric, Project, analyze, simulate
from aetherphysics.contracts import SimulationError
from aetherphysics.core import compile_project
from aetherphysics.lab_catalogue import example
from aetherphysics.oscillators import forced_oscillator


def test_modal_experiment():
    run = simulate(example("coupled"))
    modes = analyze(run, ["modes"])["modes"]
    assert modes["support"] == "supported"
    np.testing.assert_allclose(modes["squared_frequencies"], [4.0, 12.0], atol=1e-10)
    assert modes["modal_max_abs"][0] <= 1e-3 * modes["modal_max_abs"][1]
    assert analyze(simulate(example("spring")), ["modes"])["modes"]["support"] == "unsupported"


def test_driven_analytic_reference():
    p = example("driven").model_dump()
    p["solver"].update(method="DOP853", dt=0.02, steps=250, sample_stride=2)
    run = simulate(Project.model_validate(p))
    ref = forced_oscillator(run.time, 1.0, 4.0, 0.5, 1.0, 2.0, 0.0, 0.0, 0.0)
    np.testing.assert_allclose(run.position[:, 0, 0], ref[:, 0], rtol=1e-8, atol=1e-8)
    np.testing.assert_allclose(run.velocity[:, 0, 0], ref[:, 1], rtol=1e-8, atol=1e-8)
    # Exact zero-damping resonance, independent closed-form result.
    t = np.array([0.1, 1.0, 3.0])
    ref = forced_oscillator(t, 1.0, 4.0, 0.0, 1.0, 2.0, 0.0, 0.0, 0.0)
    np.testing.assert_allclose(ref[:, 0], np.sin(2 * t) / 8 - t * np.cos(2 * t) / 4, atol=1e-12)


def test_allocation_preflight():
    raw = example("collision").model_dump()
    prototype = raw["bodies"][0]
    raw["bodies"] = [
        {**prototype, "id": f"b{i:04d}", "position": [float(i) * 2.0, 0.0]} for i in range(2000)
    ]
    raw["constraints"] = [
        {
            "id": f"j{i:04d}",
            "type": "pin",
            "body": "b0000",
            "anchor": [0.0, 0.0],
            "other_anchor": [1.0, 0.0],
            "distance": 1.0,
        }
        for i in range(5000)
    ]
    raw["solver"].update(steps=9999, sample_stride=1)
    with pytest.raises(SimulationError, match="2 GiB"):
        compile_project(Project.model_validate(raw))


def test_metric_contract():
    r = simulate(example("spring"))
    for data in analyze(r, ["energy", "period", "contact", "solver"]).values():
        assert Metric.model_validate(data).sample_count == len(r.time)
    with pytest.raises(TypeError):
        r.solver_diagnostics["new"] = 1
