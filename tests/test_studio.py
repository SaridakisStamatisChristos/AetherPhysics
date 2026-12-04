import time
from aetherphysics.lab_catalogue import example,catalogue
from aetherphysics.contracts import canonical


def test_qt_scene_roundtrip(tmp_path):
    from PySide6.QtWidgets import QApplication
    from aetherphysics.gui import Studio
    from aetherphysics import load_project
    app=QApplication.instance() or QApplication([])
    w=Studio(workspace=tmp_path)
    w.show();app.processEvents()
    try:
        assert len(catalogue())>=12
        w.add_body("point")
        assert len(w.project.bodies)==2
        w.add_spring()
        k=w.project.forces[-1].id
        w.edit_field("forces",k,"k","9")
        assert w.project.forces[-1].k==9.
        w.undo();assert w.project.forces[-1].k==4.
        w.redo();assert w.project.forces[-1].k==9.
        path=tmp_path/"实验.aphys.json";path.write_bytes(canonical(w.project))
        assert canonical(load_project(path))==canonical(w.project)
        for size in [(1024,768),(1920,1080)]:
            w.resize(*size);app.processEvents()
            assert w.canvas.width()>0 and w.canvas.height()>0
        w.replace_project(example("spring"));w.start()
        deadline=time.monotonic()+15
        while w.thread is not None and time.monotonic()<deadline:
            app.processEvents();time.sleep(.01)
        assert w.thread is None and w.run is not None and w.run.status=="COMPLETED"
        w.slider.setValue(2);app.processEvents()
        assert w.canvas.t==w.run.time[2]
    finally:
        w.close();app.processEvents()
