"""Additional independent schema, ordering, and resource acceptance fixtures."""

import copy
import random

import numpy as np
import pytest

from aetherphysics import Project, simulate
from aetherphysics.contracts import SimulationError, digest
from aetherphysics.core import compile_project
from aetherphysics.lab_catalogue import catalogue, example


@pytest.mark.parametrize(
    "path,value",
    [
        (("schema_version",), 2),
        (("project_id",), "bad/id"),
        (("revision",), -1),
        (("title",), ""),
        (("units",), "cm"),
        (("world", "dimension"), 3),
        (("world", "gravity"), [0, 0, 0]),
        (("backend",), "unknown"),
        (("bodies",), []),
        (("solver", "method"), "unknown"),
        (("solver", "dt"), 0),
        (("solver", "dt"), -1),
        (("solver", "dt"), float("nan")),
        (("solver", "dt"), 1e-20),
        (("solver", "steps"), 1.5),
        (("solver", "steps"), 0),
        (("solver", "steps"), 10_000_001),
        (("solver", "sample_stride"), 0),
        (("solver", "seed"), -1),
        (("solver", "rtol"), 0),
        (("solver", "atol"), -1),
        (("forces", 0, "body"), "orphan"),
        (("forces", 0, "k"), -1),
        (("forces", 0, "damping"), -1),
        (("forces", 0, "rest_length"), -1),
        (("forces", 0, "anchor"), [1]),
        (("display", "theme"), "unknown"),
    ],
)
def test_bad_projects(path, value):
    raw = example("spring").model_dump()
    target = raw
    for part in path[:-1]:
        target = target[part]
    target[path[-1]] = value
    with pytest.raises(ValueError):
        Project.model_validate(raw)


def test_duplicate_ids():
    raw = example("spring").model_dump()
    raw["bodies"].append(copy.deepcopy(raw["bodies"][0]))
    with pytest.raises(ValueError):
        Project.model_validate(raw)


def test_nonconvex_and_reversed():
    raw = example("collision").model_dump()
    for points in ([[0, 0], [1, 0], [0.5, 0.1], [1, 1], [0, 1]], [[0, 0], [0, 1], [1, 0]]):
        raw["bodies"][0]["geometry"] = {"type": "polygon", "vertices": points}
        with pytest.raises(ValueError):
            Project.model_validate(raw)


def test_semantic_hash_and_order():
    for name in ("spring", "collision"):
        p = example(name)
        raw = p.model_dump(mode="json")
        assert digest(p) == digest(Project.model_validate(dict(reversed(list(raw.items())))))
        assert digest(p) == digest(Project.model_validate_json(p.model_dump_json()))
        raw["bodies"][0]["position"][0] += 0.125
        assert digest(p) != digest(Project.model_validate(raw))
    raw = example("three-body").model_dump()
    ref = compile_project(raw)
    rng = random.Random(741)
    for _ in range(50):
        rng.shuffle(raw["bodies"])
        cfg = compile_project(raw)
        assert cfg.body_ids == ref.body_ids
        np.testing.assert_array_equal(cfg.initial, ref.initial)
        assert dict(cfg.index) == dict(ref.index)


def test_resource_preflight():
    raw = example("spring").model_dump()
    raw["solver"].update(steps=10000, sample_stride=1)
    with pytest.raises(SimulationError, match="sample stride"):
        compile_project(raw)


@pytest.mark.parametrize("lab", [x["id"] for x in catalogue()])
def test_catalogue_runs(lab):
    run = simulate(example(lab))
    assert run.status == "COMPLETED", run.reason
    assert len(run.time) > 1 and np.isfinite(run.position).all()
    assert np.isfinite(run.velocity).all() and np.isfinite(run.energy).all()
    assert np.all(np.diff(run.time) > 0)


def test_long_verlet_energy():
    raw = example("spring").model_dump()
    raw["solver"].update(dt=0.02, steps=15708, sample_stride=4)
    run = simulate(Project.model_validate(raw))
    assert run.status == "COMPLETED"
    assert np.max(abs(run.energy - run.energy[0])) / abs(run.energy[0]) <= 0.002
