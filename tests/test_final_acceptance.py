"""Independent remaining A–F predicates: persisted bytes, installed CLI, Qt paint and deletion."""

import csv
import hashlib
import json
import os
import subprocess
import sysconfig
import zipfile
from pathlib import Path

import numpy as np
import pytest
from PySide6.QtWidgets import QApplication, QMessageBox

from aetherphysics import CancelToken, Project, export, import_bundle, simulate, state_digest
from aetherphysics.contracts import canonical
from aetherphysics.core import compile_project
from aetherphysics.gui import Canvas, Studio
from aetherphysics.journal import Journal
from aetherphysics.lab_catalogue import example


@pytest.mark.parametrize("kind", ["spring", "collision"])
def test_persisted_partial_exports(tmp_path, kind):
    token = CancelToken()
    scene = example(kind)
    run = simulate(scene, cancel_token=token, on_progress=lambda *args: token.cancel())
    assert run.status == "CANCELLED" and len(run.time) >= 2
    fields = {"time", "position", "velocity", "energy", "momentum", "external_work", "dissipation"}
    rigid = kind == "collision"
    if rigid:
        fields.update(("angle", "omega", "penetration", "constraint_error"))
    unsupported = ["dissipation"] if rigid else []
    digest = state_digest(run)
    for fmt in ("csv", "npz", "json", "jsonl", "svg", "png", "mp4", "bundle"):
        path = tmp_path / (kind + "." + fmt)
        opts = {"width": 640, "height": 360} if fmt in ("svg", "png", "mp4") else {}
        if fmt == "mp4":
            opts.update(fps=10)
        export(run, fmt, path, **opts)
        if fmt == "bundle":
            with zipfile.ZipFile(path) as z:
                m = json.loads(z.read("manifest.json"))
                assert m["status"] == "CANCELLED"
                assert m["unsupported_fields"] == unsupported
                assert m["body_ids"] == list(run.config.body_ids)
                assert m["state_digest"] == digest
            restored = import_bundle(path)
            assert state_digest(restored) == digest
            for field in fields:
                np.testing.assert_array_equal(getattr(restored, field), getattr(run, field))
            continue
        meta = json.loads(path.with_name(path.name + ".json").read_bytes())
        assert meta["status"] == "CANCELLED"
        assert meta["state_digest"] == digest
        assert meta["body_ids"] == list(run.config.body_ids)
        assert meta["unsupported_fields"] == unsupported
        assert meta["unit_system"] == scene.units
        assert meta["sha256"] == hashlib.sha256(path.read_bytes()).hexdigest()
        assert meta["start"] == run.time[0] and meta["end"] == run.time[-1]
        if fmt == "csv":
            with path.open(newline="", encoding="utf-8") as stream:
                reader = csv.DictReader(stream)
                assert reader.fieldnames == [
                    "time_s",
                    "body_id",
                    "x_m",
                    "y_m",
                    "vx_m_s",
                    "vy_m_s",
                    "theta_rad",
                    "omega_rad_s",
                ]
                rows = list(reader)
            assert len(rows) == len(run.time) * len(run.config.body_ids)
            assert len(rows) == meta["rows"]
            for index, row in enumerate(rows):
                k, j = divmod(index, len(run.config.body_ids))
                assert row["body_id"] == run.config.body_ids[j]
                assert float(row["time_s"]) == run.time[k]
                assert float(row["x_m"]) == run.position[k, j, 0]
                assert float(row["vy_m_s"]) == run.velocity[k, j, 1]
                if rigid:
                    assert float(row["theta_rad"]) == run.angle[k, j]
                    assert float(row["omega_rad_s"]) == run.omega[k, j]
                else:
                    assert row["theta_rad"] == row["omega_rad_s"] == ""
        elif fmt == "npz":
            with np.load(path, allow_pickle=False) as data:
                assert set(data.files) == fields == set(meta["arrays"])
                for key in fields:
                    np.testing.assert_array_equal(data[key], getattr(run, key))
                    assert meta["arrays"][key]["shape"] == list(data[key].shape)
                    assert data[key].dtype == np.dtype("<f8")
        elif fmt == "json":
            assert json.loads(path.read_bytes())["metadata"]["status"] == "CANCELLED"
        elif fmt == "jsonl":
            assert path.read_bytes().splitlines() == list(run.events)
    assert state_digest(run) == digest


def test_installed_commands_outside_checkout(tmp_path):
    exe = Path(sysconfig.get_path("scripts")) / (
        "aetherphysics.exe" if os.name == "nt" else "aetherphysics"
    )
    assert exe.is_file()

    def cmd(*args, parse=True):
        p = subprocess.run(
            [str(exe), *map(str, args)],
            cwd=tmp_path,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=90,
            check=False,
        )
        assert p.returncode == 0, (args, p.stdout, p.stderr)
        return json.loads(p.stdout) if parse else p.stdout

    assert cmd("doctor", "--json")["capabilities"]
    assert cmd("schema", "--json") == Project.model_json_schema()
    assert len(cmd("examples", "list")) >= 12
    scene_path = tmp_path / "space test.json"
    cmd("examples", "copy", "spring", "--out", scene_path)
    assert cmd("validate", scene_path, "--json")["valid"]
    result = cmd("run", scene_path, "--out", tmp_path / "runs", "--json")
    root = Path(result["path"])
    scene = example("spring")
    run = simulate(scene)
    assert result["state_digest"] == state_digest(run)
    assert "energy" in cmd("analyze", root, "--metric", "energy", "--json")
    comparison = tmp_path / "comparison.json"
    assert cmd("compare", root, root, "--out", comparison)["position_rms"] == 0
    assert comparison.is_file()
    scalar = cmd(
        "sweep",
        scene_path,
        "--parameter",
        "forces.s1.k",
        "--values",
        "1,4,9",
        "--out",
        tmp_path / "scalar",
    )
    assert len(scalar["runs"]) == 3
    grid = cmd(
        "sweep-grid",
        scene_path,
        "--grid",
        '{"forces.s1.k":[1,4]}',
        "--out",
        tmp_path / "grid",
    )
    assert len(grid["runs"]) == 2
    for fmt in ("svg", "png", "csv", "npz", "json", "jsonl", "mp4", "bundle"):
        dest = tmp_path / ("export." + fmt)
        opts = ["--view", "energy"] if fmt == "png" else []
        if fmt == "mp4":
            opts = ["--fps", "10", "--width", "640", "--height", "360", "--end", "0.2"]
        cmd("export", root, "--format", fmt, "--out", dest, *opts)
        assert dest.is_file()
    bundle = tmp_path / "separate.aetherbundle"
    cmd("bundle", root, "--out", bundle)
    assert (
        cmd("import", bundle, "--out", tmp_path / "import")["state_digest"]
        == result["state_digest"]
    )
    j = Journal(compile_project(scene), tmp_path / "journal")
    fields = ("time", "position", "velocity", "energy", "momentum", "external_work", "dissipation")
    j.sample({k: getattr(run, k)[0] for k in fields})
    assert cmd("recover", j.path, "--out", tmp_path / "recovered")["status"] == "FAILED"
    assert "usage:" in cmd("gui", "--help", parse=False)
    cmd("gui", scene_path, "--smoke", parse=False)


def test_linked_deletion_cancel_confirm_undo(tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])
    w = Studio(workspace=tmp_path)
    try:
        w.add_body("point")
        w.select_entity("bodies", "m1")
        before = canonical(w.project)
        decisions = iter((QMessageBox.StandardButton.No, QMessageBox.StandardButton.Yes))
        prompts = []

        def question(*args):
            prompts.append(args[2])
            return next(decisions)

        monkeypatch.setattr(QMessageBox, "question", question)
        w.delete()
        assert canonical(w.project) == before
        w.delete()
        assert len(prompts) == 2 and "linked" in prompts[0]
        assert all(b.id != "m1" for b in w.project.bodies)
        assert all(getattr(f, "body", None) != "m1" for f in w.project.forces)
        w.undo()
        assert canonical(w.project) == before
    finally:
        w.close()
        app.processEvents()


def test_qt_force_arrow_against_hooke_law():
    app = QApplication.instance() or QApplication([])
    canvas = Canvas()
    canvas.resize(640, 480)
    canvas.show()
    try:
        scene = example("spring")
        canvas.update_state(scene, np.array([[1.0, 0.0]]), np.zeros((1, 2)))
        app.processEvents()
        image = canvas.grab().toImage()
        ratio = image.devicePixelRatio()
        cx = round((canvas.width() / 2 + 100) * ratio)
        cy = round(canvas.height() / 2 * ratio)

        def amber(x, y):
            c = image.pixelColor(x, y)
            return c.red() > 200 and 115 < c.green() < 215 and c.blue() < 140

        # F=-kx=-4 N, v=0. The independent physical prediction is leftward.
        # The production legend normalizes the largest force to 65 logical px.
        left = round(35 * ratio)
        right = round(15 * ratio)
        assert any(
            amber(cx - left + dx, cy + dy) for dx in range(-8, 9) for dy in range(-2, 3)
        )
        assert not any(amber(cx + right, cy + dy) for dy in range(-2, 3))
        assert canvas.camera().project(1, 1)[1] < canvas.camera().project(1, 0)[1]
    finally:
        canvas.close()
        app.processEvents()


def test_explicit_saved_sample_override_preserves_default_and_budget():
    scene = example("spring")
    raw = scene.model_dump()
    assert "saved_sample_limit" not in json.loads(canonical(scene))["solver"]
    raw["solver"].update(steps=99_999, sample_stride=1)
    from aetherphysics.contracts import SimulationError

    with pytest.raises(SimulationError, match="sample stride"):
        compile_project(raw)
    raw["solver"]["saved_sample_limit"] = 100_000
    cfg = compile_project(raw)
    assert cfg.max_samples == 100_000
    assert json.loads(cfg.project_bytes)["solver"]["saved_sample_limit"] == 100_000
    raw["solver"]["steps"] = 100_000
    with pytest.raises(SimulationError, match="sample stride"):
        compile_project(raw)
