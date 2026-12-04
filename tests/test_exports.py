import csv
import xml.etree.ElementTree as ET
import zipfile

import numpy as np
import pytest

from aetherphysics import bundle, export, import_bundle, simulate, state_digest
from aetherphysics.contracts import SimulationError
from aetherphysics.lab_catalogue import example
from aetherphysics.plates import frame_times


def test_data_exports(tmp_path):
    r = simulate(example("spring"))
    csv_path = tmp_path / "trajectory.csv"
    meta = export(r, "csv", csv_path)
    rows = list(csv.DictReader(csv_path.open()))
    assert len(rows) == len(r.time) * len(r.config.body_ids)
    assert float(rows[-1]["x_m"]) == r.position[-1, 0, 0]
    assert meta["status"] == "COMPLETED"
    with pytest.raises(SimulationError):
        export(r, "csv", csv_path)
    path = tmp_path / "trajectory.npz"
    export(r, "npz", path)
    with np.load(path, allow_pickle=False) as z:
        np.testing.assert_array_equal(z["position"], r.position)
    b = tmp_path / "experiment.aetherbundle"
    bundle(r, b)
    loaded = import_bundle(b)
    assert state_digest(loaded) == state_digest(r)
    assert loaded.run_id == r.run_id
    hostile = tmp_path / "hostile.zip"
    with zipfile.ZipFile(hostile, "w") as z:
        z.writestr("../escape", "bad")
    with pytest.raises(SimulationError):
        import_bundle(hostile)


def test_svg_png(tmp_path):
    from PIL import Image

    r = simulate(example("spring"))
    path = tmp_path / "plate.svg"
    export(r, "svg", path, view="scene", width=800, height=600)
    root = ET.parse(path).getroot()
    assert root.tag.endswith("svg")
    assert not any(e.tag.endswith("image") or e.tag.endswith("script") for e in root.iter())
    path = tmp_path / "energy.png"
    export(r, "png", path, view="energy", width=800, height=600)
    assert Image.open(path).size == (800, 600)


def test_frame_map():
    t = frame_times(0, 10, 30)
    assert len(t) == 300 and t[0] == 0 and t[-1] == 299 / 30
    assert len(frame_times(0, 10, 30, 2)) == 150
    assert len(frame_times(0.1, 0.2, 30)) == 3


def test_short_video(tmp_path):
    r = simulate(example("spring"))
    p = tmp_path / "clip.mp4"
    meta = export(r, "mp4", p, width=640, height=360, fps=10, start=0, end=0.3)
    assert meta["frame_count"] == 3 and abs(meta["duration"] - 0.3) < 0.1
    assert p.stat().st_size > 0
