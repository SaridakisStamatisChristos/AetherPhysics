"""Native Qt offscreen interactions; actual user-desktop review remains separate."""

import time

import numpy as np
from PySide6.QtWidgets import QApplication

from aetherphysics import Project, simulate, state_digest
from aetherphysics.gui import Studio
from aetherphysics.lab_catalogue import example


def pump(app, predicate, timeout=15):
    end = time.monotonic() + timeout
    while not predicate() and time.monotonic() < end:
        app.processEvents()
        time.sleep(0.005)
    app.processEvents()
    assert predicate()


def test_three_labs_and_close(tmp_path):
    app = QApplication.instance() or QApplication([])
    w = Studio(workspace=tmp_path)
    w.show()
    try:
        for name in ("spring", "projectile", "collision"):
            w.replace_project(example(name))
            assert w.gallery.currentData() == name
            w.start()
            pump(app, lambda: w.thread is None)
            assert w.run.status == "COMPLETED"
            assert state_digest(w.run) == state_digest(simulate(example(name)))
            idx = min(4, len(w.run.time) - 1)
            w.slider.setValue(idx)
            app.processEvents()
            assert w.canvas.t == w.run.time[idx]
            np.testing.assert_array_equal(w.canvas.q, w.run.position[idx])
        p = example("spring").model_dump()
        p["solver"].update(steps=1_000_000, sample_stride=1000)
        w.replace_project(Project.model_validate(p))
        w.start()
        w.close()
        pump(app, lambda: w.thread is None)
        assert w.history[-1][0].status == "CANCELLED"
        assert (w.history[-1][1] / "manifest.json").is_file()
    finally:
        w.close()
        app.processEvents()
