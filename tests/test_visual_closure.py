from PySide6.QtWidgets import QApplication

from aetherphysics import simulate, state_digest
from aetherphysics.gui import Studio, grid_ticks, lab_icon
from aetherphysics.lab_catalogue import example


def test_grid_coordinates():
    assert grid_ticks(-0.9, 1.1, 0.5) == [-0.5, 0.0, 0.5, 1.0]


def test_icons_and_contact_overlay():
    app = QApplication.instance() or QApplication([])
    assert not lab_icon(example("spring")).isNull()
    w = Studio()
    try:
        r = simulate(example("collision"))
        before = state_digest(r)
        w.display_run(r)
        assert w.contact_index
        index = min(w.contact_index)
        w.seek(index)
        assert w.canvas.contacts
        w.canvas.fit()
        assert state_digest(r) == before
        w.plot_kind.setCurrentText("Normal impulse")
        assert w.plot.listDataItems()
    finally:
        w.close()
        app.processEvents()
