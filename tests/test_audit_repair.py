"""R7 falsifiers for the SOTA audit findings, not happy-path coverage only."""

import itertools
import json
import math
import subprocess
import sys
from dataclasses import replace

import numpy as np
import pytest

from aetherphysics import Project, load_run, simulate, state_digest, sweep, sweep_grid
from aetherphysics.analysis import compare_phase, compare_runs, sinusoid_fit
from aetherphysics.contracts import SimulationError, canonical, strict_loads
from aetherphysics.core import compile_project, immutable
from aetherphysics.journal import Journal, recover_journal
from aetherphysics.lab_catalogue import example
from aetherphysics.storage import file_hash, seal


def test_resealed_provenance(tmp_path, monkeypatch):
    monkeypatch.setenv("AETHER_CANDIDATE_SHA", "source-a")
    run = simulate(example("spring"), output_dir=tmp_path / "a")
    restored = load_run(tmp_path / "a" / run.run_id)
    monkeypatch.setenv("AETHER_CANDIDATE_SHA", "source-b")
    dest = seal(restored, tmp_path / "b")
    meta = json.loads((dest / "manifest.json").read_text())
    assert meta["source_revision"] == "source-a"
    assert state_digest(restored) == state_digest(run)


def test_tampered_semantic_metadata(tmp_path):
    r = simulate(example("spring"), output_dir=tmp_path)
    root = tmp_path / r.run_id
    path = root / "manifest.json"
    original = json.loads(path.read_text())
    for key, value in [
        ("end_s", 123.0),
        ("unit_system", "dimensionless"),
        ("unsupported_fields", ["energy"]),
    ]:
        path.write_bytes(canonical({**original, key: value}))
        with pytest.raises(SimulationError):
            load_run(root)
    path.write_bytes(canonical(original))
    # A hostile author can recompute checksums. Object dtype must still be rejected.
    trajectory = root / "trajectory.npz"
    with np.load(trajectory, allow_pickle=False) as data:
        arrays = {k: data[k] for k in data.files}
    arrays["position"] = np.empty(arrays["position"].shape, dtype=object)
    np.savez(trajectory, **arrays)
    original["files"]["trajectory.npz"] = {
        "size": trajectory.stat().st_size,
        "sha256": file_hash(trajectory),
    }
    path.write_bytes(canonical(original))
    with pytest.raises(SimulationError, match="array header"):
        load_run(root)


def test_impossible_completed_record(tmp_path):
    r = simulate(example("spring"))
    fields = ("time", "position", "velocity", "energy", "momentum", "external_work", "dissipation")
    truncated = replace(r, **{k: immutable(getattr(r, k)[:2]) for k in fields})
    with pytest.raises(SimulationError, match="configured horizon"):
        seal(truncated, tmp_path)
    shifted = replace(r, position=immutable(r.position + 1))
    with pytest.raises(SimulationError, match="initial state"):
        seal(shifted, tmp_path)


def test_journal_failed_commit_does_not_retry(tmp_path, monkeypatch):
    p = example("spring")
    r = simulate(p)
    j = Journal(compile_project(p), tmp_path)
    fields = ("time", "position", "velocity", "energy", "momentum", "external_work", "dissipation")

    def row(i):
        return {k: getattr(r, k)[i] for k in fields}

    j.sample(row(0))
    j.sample(row(1))
    original = j.checkpoint

    def fail():
        raise OSError("injected checkpoint rename failure")

    monkeypatch.setattr(j, "checkpoint", fail)
    with pytest.raises(SimulationError, match="checkpoint failed"):
        j.flush()
    monkeypatch.setattr(j, "checkpoint", original)
    with pytest.raises(SimulationError, match="writer failed"):
        j.finish(r)
    recovered = recover_journal(j.path, tmp_path / "recovered")
    assert recovered.status == "FAILED" and len(recovered.time) == 1


def test_terminal_event_checkpoint(tmp_path, monkeypatch):
    from aetherphysics import journal

    p = example("projectile").model_dump()
    p["bodies"][0]["velocity"] = [1.0, -1.0]

    def fail(*args):
        raise OSError("injected final seal failure")

    monkeypatch.setattr(journal, "seal", fail)
    with pytest.raises(OSError):
        simulate(Project.model_validate(p), output_dir=tmp_path)
    monkeypatch.setattr(journal, "seal", seal)
    [path] = tmp_path.glob(".journal-*")
    r = recover_journal(path, tmp_path / "recovered")
    assert len(r.events) == 1 and json.loads(r.events[0])["kind"] == "floor_crossing"
    assert r.time[-1] == 0.0 and r.status == "FAILED"


def test_bounded_iterables():
    p = example("spring")
    for f, args in [
        (sweep, (p, "forces.s1.k", itertools.count())),
        (sweep_grid, (p, {"forces.s1.k": itertools.count()})),
    ]:
        with pytest.raises(SimulationError, match="256"):
            f(*args)
    with pytest.raises(ValueError):
        strict_loads('{"x":1e309}')


def test_phase_and_compare():
    t = np.linspace(0, 20 * math.pi, 5001)
    fit = sinusoid_fit(t, 2 * np.sin(t + 0.63) + 0.5, 1.0)
    assert fit["phase_rad"] == pytest.approx(0.63, abs=1e-10)
    assert fit["amplitude"] == pytest.approx(2.0, rel=0.005)
    with pytest.raises(SimulationError):
        sinusoid_fit(t[::100], np.sin(t[::100]), 1.0)
    p = example("spring").model_dump()
    p["solver"].update(dt=0.01, steps=4000, sample_stride=3, method="DOP853")
    a = simulate(Project.model_validate(p))
    phase = 0.4
    p["bodies"][0].update(position=[math.cos(phase), 0.0], velocity=[-2 * math.sin(phase), 0.0])
    b = simulate(Project.model_validate(p))
    assert compare_phase(a, b, "m1", "position.x", 2.0)["phase_difference_rad"] == pytest.approx(
        phase, abs=0.005
    )
    assert compare_runs(a, a)["position_rms"] == 0.0
    p["units"] = "dimensionless"
    with pytest.raises(SimulationError, match="units"):
        compare_runs(a, simulate(Project.model_validate(p)))
    with pytest.raises(SimulationError, match="overlapping"):
        compare_runs(a, replace(b, time=immutable(b.time + 100.0)))


def test_cli_grid_and_protected_input(tmp_path):
    def cmd(*args):
        return subprocess.run(
            [sys.executable, "-m", "aetherphysics", *map(str, args)],
            cwd=tmp_path,
            capture_output=True,
            text=True,
            check=False,
        )

    scene = tmp_path / "input.json"
    scene.write_bytes(canonical(example("spring")))
    p = cmd(
        "sweep-grid", scene, "--grid", '{"forces.s1.k":[1,4]}', "--out", tmp_path / "grid", "--json"
    )
    assert p.returncode == 0, p.stderr
    result = json.loads(p.stdout)
    assert len(result["runs"]) == 2
    run = simulate(example("spring"), output_dir=tmp_path / "runs")
    root = tmp_path / "runs" / run.run_id
    before = (root / "project.json").read_bytes()
    p = cmd("export", root, "--format", "csv", "--out", root / "project.json", "--overwrite")
    assert p.returncode == 5
    assert (root / "project.json").read_bytes() == before
