"""Exercise real Qt handlers and independent rendered-pixel and CLI boundaries."""

import json
import time
import xml.etree.ElementTree as ET

import numpy as np
from PIL import Image
from PySide6 import QtCore as C
from PySide6 import QtWidgets as W
from PySide6.QtTest import QTest

from aetherphysics import Project, export, simulate, state_digest
from aetherphysics.gui import Studio
from aetherphysics.lab_catalogue import catalogue, example
from aetherphysics.scene_render import PALETTES


def wait(app, window):
    end = time.monotonic() + 15
    while window.thread is not None and time.monotonic() < end:
        app.processEvents()
        time.sleep(0.005)
    app.processEvents()
    assert window.thread is None


def contrast(a, b):
    def luminance(s):
        rgb = [int(s[i : i + 2], 16) / 255 for i in (1, 3, 5)]
        rgb = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in rgb]
        return sum(x * y for x, y in zip(rgb, [0.2126, 0.7152, 0.0722], strict=True))

    x, y = sorted((luminance(a), luminance(b)))
    return (y + 0.05) / (x + 0.05)


def test_guided_spring_export(tmp_path, monkeypatch):
    app = W.QApplication.instance() or W.QApplication([])
    w = Studio(workspace=tmp_path)
    w.show()
    app.processEvents()
    try:
        # Action 1: choose laboratory; action 2: select body; action 3: edit mass.
        for item in catalogue():
            w.gallery.setCurrentIndex(w.gallery.findData(item["id"]))
            assert w.project.project_id == example(item["id"]).project_id
        w.gallery.setCurrentIndex(w.gallery.findData("spring"))
        w.select_entity("bodies", "m1")
        field = w.inspect_host.findChild(W.QLineEdit, "field_mass")
        assert field is not None
        field.setFocus()
        field.selectAll()
        QTest.keyClicks(field, "0.5")
        QTest.keyClick(field, C.Qt.Key.Key_Return)
        app.processEvents()
        assert w.project.bodies[0].mass == 0.5
        # Action 4: run, action 5: read period (not a mutating action).
        w.actions["Run"].trigger()
        wait(app, w)
        assert w.run.status == "COMPLETED"
        assert "Predicted period: 2.22144" in w.metrics.text()
        before = state_digest(w.run)
        for size in [(1024, 768), (1920, 1080)]:
            w.resize(*size)
            app.processEvents()
            button = w.bar.widgetForAction(w.actions["Run"])
            assert button.isVisible() and w.canvas.width() > 0 and w.canvas.height() > 0
            assert w.bar.rect().contains(button.geometry())
        for speed in ("0.5", "2", "4"):
            w.speed.setCurrentText(speed)
            w.play()
            w.replay_tick()
            w.stop_replay()
            assert state_digest(w.run) == before
        # Actions 5–8: export, format, path, view. Dialog choices are simulated.
        dest = tmp_path / "energy.svg"
        selections = iter([("svg", True), ("energy", True)])
        monkeypatch.setattr(W.QInputDialog, "getItem", lambda *a, **k: next(selections))
        monkeypatch.setattr(W.QFileDialog, "getSaveFileName", lambda *a, **k: (str(dest), ""))
        w.actions["Export"].trigger()
        wait(app, w)
        assert dest.is_file() and ET.parse(dest).getroot().tag.endswith("svg")
        assert json.loads((tmp_path / "energy.svg.json").read_text())["state_digest"] == before
        for p in PALETTES.values():
            assert contrast(p["text"], p["background"]) >= 4.5
            assert contrast(p["text"], p["panel"]) >= 4.5
    finally:
        w.close()
        app.processEvents()


def test_png_body_landmark_and_svg_links(tmp_path):
    p = example("collision").model_dump()
    p["display"]["show_trails"] = False
    r = simulate(Project.model_validate(p))
    path = tmp_path / "scene.png"
    meta = export(r, "png", path, width=1000, height=700, time_s=0.0)
    rgb = np.asarray(Image.open(path).convert("RGB"), dtype=int)
    # Independent pixel detector: exact interior body color. No renderer transform is reused.
    color = np.array([71, 168, 189])
    mask = np.max(np.abs(rgb - color), axis=-1) <= 2
    yy, xx = np.nonzero(mask)
    assert len(xx) > 100
    measured = np.array([xx.mean(), yy.mean()])
    landmark = next(x for x in meta["landmarks"] if x["body_id"] == "a")
    assert np.linalg.norm(measured - landmark["pixel"]) <= 2
    np.testing.assert_array_equal(landmark["world"], r.position[0, 0])
    path = tmp_path / "plot.svg"
    export(r, "svg", path, view="energy")
    root = ET.parse(path).getroot()
    for element in root.iter():
        assert not element.tag.endswith(("script", "image"))
        for key, value in element.attrib.items():
            if key.endswith("href"):
                assert value.startswith("#")
