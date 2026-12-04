"""Native PySide6 scientific studio. Physics executes in a cancellable worker."""

from __future__ import annotations

import json
import math
import time
from pathlib import Path

import numpy as np
import pyqtgraph as pg
from PySide6 import QtCore as C
from PySide6 import QtGui as G
from PySide6 import QtWidgets as W

from . import (
    CancelToken,
    Project,
    RunControl,
    analyze,
    compare_runs,
    load_project,
    load_run,
    simulate,
    sweep,
)
from .analysis import observable
from .contact_analysis import impulse_history
from .contracts import SimulationError, canonical
from .core import compile_project
from .journal import atomic_bytes
from .lab_catalogue import catalogue, example
from .mechanics import evaluate
from .scene_render import (
    COLORS,
    PALETTES,
    Camera,
    bounds,
    minmax_envelope,
    primitives,
    replay_state,
    spring_polyline,
)

pg.setConfigOptions(useOpenGL=False, antialias=True)


def grid_ticks(lo, hi, step):
    first = math.ceil(lo / step)
    last = math.floor(hi / step)
    if last - first > 200:
        return []
    return [i * step for i in range(first, last + 1)]


def lab_icon(project):
    """Original CPU preview of the actual initial geometry, not a stock thumbnail."""
    pix = G.QPixmap(96, 64)
    pix.fill(G.QColor("#101b2c"))
    paint = G.QPainter(pix)
    paint.setRenderHint(G.QPainter.RenderHint.Antialiasing)
    cfg = compile_project(project)
    q = cfg.initial[0]
    angles = (
        None
        if project.backend == "point"
        else [b.angle for b in sorted(project.bodies, key=lambda x: x.id)]
    )
    center, span = bounds(project, q, angles, None)
    camera = Camera(
        float(center[0]),
        float(center[1]),
        min(84 / max(span[0], 0.1), 52 / max(span[1], 0.1)),
        96,
        64,
    )

    def pt(v):
        return C.QPointF(*camera.project(*v))

    for item in primitives(project, q, angles):
        color = G.QColor(item.get("color", "#91a8bd"))
        paint.setPen(G.QPen(color, 1.5))
        paint.setBrush(color)
        kind = item["kind"]
        if kind in ("point", "circle"):
            radius = max(3, item.get("radius", 0.02) * camera.scale)
            paint.drawEllipse(pt(item["center"]), radius, radius)
        elif kind == "polygon":
            paint.drawPolygon(G.QPolygonF([pt(x) for x in item["vertices"]]))
        elif kind in ("spring", "joint", "segment"):
            paint.drawLine(pt(item["a"]), pt(item["b"]))
    paint.end()
    return G.QIcon(pix)


class Canvas(W.QWidget):
    selected = C.Signal(str)

    def __init__(self):
        super().__init__()
        self.setMinimumSize(250, 220)
        self.setAccessibleName("Physical world viewport")
        self.project = None
        self.q = None
        self.v = None
        self.a = None
        self.trails = None
        self.selection = None
        self.t = 0.0
        self.cx = 0.0
        self.cy = 0.0
        self.scale = 100.0
        self.drag = None
        self.config = None
        self.contacts = []
        self.setMouseTracking(True)

    def camera(self):
        return Camera(self.cx, self.cy, self.scale, self.width(), self.height())

    def update_state(self, p, q, v, a=None, t=0.0, trails=None, fit=False, contacts=()):
        if self.project is not p:
            try:
                self.config = compile_project(p)
            except SimulationError:
                self.config = None
        self.project = p
        self.q = np.asarray(q)
        self.v = np.asarray(v)
        self.a = a
        self.t = t
        self.trails = trails
        self.contacts = contacts
        if fit:
            self.fit()
        self.update()

    def fit(self):
        if self.project is None:
            return
        center, span = bounds(self.project, self.q, self.a, self.trails)
        self.cx, self.cy = map(float, center)
        self.scale = max(
            0.00001,
            min(
                1e8, min(max(1, self.width() - 60) / span[0], max(1, self.height() - 65) / span[1])
            ),
        )
        self.update()

    def wheelEvent(self, e):
        c = self.camera()
        before = c.inverse(e.position().x(), e.position().y())
        self.scale = max(0.00001, min(1e8, self.scale * 1.15 ** (e.angleDelta().y() / 120)))
        after = self.camera().inverse(e.position().x(), e.position().y())
        self.cx += before[0] - after[0]
        self.cy += before[1] - after[1]
        self.update()

    def mousePressEvent(self, e):
        if self.project is None:
            return
        if e.button() == C.Qt.MouseButton.LeftButton:
            cam = self.camera()
            x, y = e.position().x(), e.position().y()
            candidates = []
            for b, q in zip(sorted(self.project.bodies, key=lambda b: b.id), self.q):
                a, c = cam.project(*q)
                candidates.append((math.hypot(a - x, c - y), b.id))
            distance, id = min(candidates)
            if distance < 25:
                self.selected.emit(id)
                return
        self.drag = (e.position().x(), e.position().y())
        self.setCursor(C.Qt.CursorShape.ClosedHandCursor)

    def mouseMoveEvent(self, e):
        if self.drag is not None:
            x, y = e.position().x(), e.position().y()
            self.cx -= (x - self.drag[0]) / self.scale
            self.cy += (y - self.drag[1]) / self.scale
            self.drag = (x, y)
            self.update()

    def mouseReleaseEvent(self, e):
        self.drag = None
        self.unsetCursor()

    def paintEvent(self, e):
        p = G.QPainter(self)
        p.setRenderHint(G.QPainter.RenderHint.Antialiasing)
        if self.project is None:
            p.fillRect(self.rect(), G.QColor("#101b2c"))
            return
        palette = PALETTES[self.project.display.theme]
        p.fillRect(self.rect(), G.QColor(palette["background"]))
        cam = self.camera()
        labels = []

        def pt(v):
            return C.QPointF(*cam.project(*v))

        def pen(color, width=1, style=C.Qt.PenStyle.SolidLine):
            p.setPen(G.QPen(G.QColor(color), width, style))

        def line(a, b, color, width=1, style=C.Qt.PenStyle.SolidLine):
            pen(color, width, style)
            p.drawLine(pt(a), pt(b))

        def poly(points, color, width=1):
            pen(color, width)
            p.drawPolyline(G.QPolygonF([pt(x) for x in points]))

        def arrow(a, d, color, label="", style=C.Qt.PenStyle.SolidLine):
            if np.linalg.norm(d) <= 1e-14:
                return
            b = np.asarray(a) + d
            line(a, b, color, 1.6, style)
            tip = np.asarray(cam.project(*b))
            start = np.asarray(cam.project(*a))
            direction = tip - start
            length = np.linalg.norm(direction)
            if length < 3:
                return
            direction /= length
            normal = np.array([-direction[1], direction[0]])
            pen(color, 1.6)
            for side in (-1, 1):
                p.drawLine(C.QPointF(*tip), C.QPointF(*(tip - 9 * direction + side * 4 * normal)))
            if label and length >= 16:
                labels.append((2, C.QPointF(*(tip + 8 * normal + 3 * direction)), label, color))

        lo = cam.inverse(0, self.height())
        hi = cam.inverse(self.width(), 0)
        step = 10 ** math.floor(math.log10(75 / self.scale))
        if step * self.scale < 35:
            step *= 2
        if step * self.scale < 35:
            step *= 2.5
        if self.project.display.show_grid:
            for x in grid_ticks(lo[0], hi[0], step):
                line((x, lo[1]), (x, hi[1]), palette["grid"])
            for y in grid_ticks(lo[1], hi[1], step):
                line((lo[0], y), (hi[0], y), palette["grid"])
        line((lo[0], 0), (hi[0], 0), palette["axis"])
        line((0, lo[1]), (0, hi[1]), palette["axis"])
        pen(palette["text"])
        unit = "m" if self.project.units == "SI" else "normalized"
        p.drawText(12, 18, f"t = {self.t:.3f}  |  grid {step:g} {unit}  |  y up")
        if self.trails is not None and self.project.display.show_trails:
            for i in range(len(self.q)):
                trail = self.trails[:, i]
                trail = trail[:: max(1, len(trail) // 500)]
                poly(trail, COLORS[i % len(COLORS)], 1.2)
        for item in primitives(self.project, self.q, self.a):
            kind = item["kind"]
            selected = item["id"] == self.selection
            if kind == "floor":
                line((lo[0], item["y"]), (hi[0], item["y"]), palette["axis"], 2)
            elif kind in ("spring", "joint"):
                poly(
                    spring_polyline(item["a"], item["b"])
                    if kind == "spring"
                    else [item["a"], item["b"]],
                    palette["spring"],
                    1.8,
                )
            elif kind == "segment":
                pen(item["color"], max(2, 2 * item["radius"] * self.scale))
                p.drawLine(pt(item["a"]), pt(item["b"]))
            elif kind == "polygon":
                p.setBrush(G.QColor(item["color"]))
                pen(palette["text"] if selected else item["color"], 2)
                p.drawPolygon(G.QPolygonF([pt(x) for x in item["vertices"]]))
            else:
                radius = 5 if kind == "point" else item["radius"] * self.scale
                center = pt(item["center"])
                p.setBrush(G.QColor(item["color"]))
                pen(palette["text"] if selected else item["color"], 2)
                p.drawEllipse(center, radius, radius)
                if kind == "circle":
                    line(
                        item["center"],
                        item["center"]
                        + item["radius"]
                        * np.array([math.cos(item["angle"]), math.sin(item["angle"])]),
                        palette["text"],
                        1.4,
                    )
            if kind in ("circle", "point", "polygon"):
                pen(palette["text"])
                center = pt(item["center"])
                labels.append(
                    (0, C.QPointF(center.x() + 10, center.y() - 9), item["id"], palette["text"])
                )
        if self.config is not None and np.sum(self.config.mass) > 0:
            com = np.sum(self.q * self.config.mass[:, None], axis=0) / np.sum(self.config.mass)
            center = pt(com)
            pen(palette["text"], 1.5)
            p.drawLine(C.QPointF(center.x() - 7, center.y()), C.QPointF(center.x() + 7, center.y()))
            p.drawLine(C.QPointF(center.x(), center.y() - 7), C.QPointF(center.x(), center.y() + 7))
            labels.append((1, C.QPointF(center.x() + 9, center.y() + 15), "COM", palette["text"]))
        for contact in self.contacts:
            payload = contact["payload"]
            normal = np.asarray(payload["normal_a_to_b"])
            tangent = np.array([-normal[1], normal[0]])
            for pair in payload["points"]:
                origin = (np.asarray(pair["a"]) + np.asarray(pair["b"])) / 2
                center = pt(origin)
                pen("#edb76b", 2)
                p.setBrush(C.Qt.BrushStyle.NoBrush)
                p.drawEllipse(center, 4, 4)
                arrow(origin, normal * 24 / self.scale, "#edb76b", "n")
                jt = payload["tangent_impulse_on_a"]
                if abs(jt) > 1e-12:
                    arrow(
                        origin,
                        tangent * np.sign(jt) * 18 / self.scale,
                        "#df8be9",
                        "t",
                        C.Qt.PenStyle.DotLine,
                    )
        vmax = float(np.max(np.linalg.norm(self.v, axis=1)))
        vscale = 65 / (max(1.0, vmax) * self.scale)
        for q, v in zip(self.q, self.v):
            arrow(q, v * vscale, palette["velocity"], "v")
        force_label = ""
        if self.project.backend == "point" and self.config is not None:
            try:
                f, _, _, _ = evaluate(
                    self.project, self.config.index, self.config.mass, self.q, self.v, self.t
                )
                fmax = float(np.max(np.linalg.norm(f, axis=1)))
                fscale = 65 / (max(1.0, fmax) * self.scale)
                for q, v in zip(self.q, f):
                    arrow(q, v * fscale, palette["force"], "F", C.Qt.PenStyle.DashLine)
                force_label = f"  |  Force: {fscale * self.scale:.1f} px/{'N' if self.project.units == 'SI' else 'normalized unit'}"
            except (ValueError, RuntimeError, ArithmeticError, SimulationError):
                force_label = "  |  Force unavailable"
        # Place body IDs first, then COM and vector labels. Preserve arrow geometry;
        # avoid overlapping text and keep dense secondary glyphs in the legend.
        occupied = []
        metrics = G.QFontMetricsF(p.font())
        area = C.QRectF(3, 24, max(0, self.width() - 6), max(0, self.height() - 56))
        for _, anchor, label, color in sorted(labels, key=lambda item: item[0]):
            for dx, dy in ((0, 0), (12, -15), (12, 15), (-32, -15), (-32, 15), (28, 0), (-48, 0)):
                baseline = anchor + C.QPointF(dx, dy)
                rect = metrics.boundingRect(label).translated(baseline).adjusted(-2, -2, 2, 2)
                if area.contains(rect) and not any(rect.intersects(other) for other in occupied):
                    occupied.append(rect)
                    p.fillRect(rect, G.QColor(palette["background"]))
                    pen(color)
                    p.drawText(baseline, label)
                    break
        pen(palette["text"])
        if self.contacts:
            p.drawText(12, self.height() - 30, "Contacts: n normal (solid) | t tangent (dotted)")
        p.drawText(
            12,
            self.height() - 12,
            f"Velocity: {vscale * self.scale:.1f} px/{'(m/s)' if self.project.units == 'SI' else 'normalized unit'}"
            + force_label,
        )


class Worker(C.QObject):
    progress = C.Signal(int, object)
    success = C.Signal(object)
    failed = C.Signal(str)
    finished = C.Signal()

    def __init__(self, task):
        super().__init__()
        self.task = task
        self.last = 0.0

    def callback(self, i, y):
        now = time.monotonic()
        if now - self.last >= 1 / 30:
            self.last = now
            self.progress.emit(i, y)

    @C.Slot()
    def run(self):
        try:
            self.success.emit(self.task(self.callback))
        except Exception as e:  # noqa: BLE001 - worker boundary must report task exceptions
            self.failed.emit(f"{getattr(e, 'code', 'ERROR')}: {e}")
        finally:
            self.finished.emit()


class Studio(W.QMainWindow):
    def __init__(self, project=None, workspace=None):
        super().__init__()
        self.setWindowTitle("AetherPhysics | Classical mechanics laboratory")
        self.resize(1360, 850)
        self.project = project or example("spring")
        self.workspace = (
            Path(
                workspace
                or C.QStandardPaths.writableLocation(
                    C.QStandardPaths.StandardLocation.AppDataLocation
                )
            )
            / "runs"
        )
        self.undo_stack = []
        self.redo_stack = []
        self.run = None
        self.history = []
        self.contact_index = {}
        self.thread = None
        self.worker = None
        self.control = None
        self.closing = False
        self.selected = None
        self.selected_group = None
        self.playing = False
        self.play_origin = 0.0
        self.wall_origin = 0.0
        self.canvas = Canvas()
        self.setCentralWidget(self.canvas)
        self.canvas.selected.connect(self.select_body)
        self.tree = W.QTreeWidget()
        self.tree.setHeaderLabel("Scene / experiments")
        self.tree.setAccessibleName("Scene entity tree")
        self.tree.currentItemChanged.connect(self.inspect)
        self.dock("Scene", self.tree, C.Qt.DockWidgetArea.LeftDockWidgetArea)
        self.inspect_host = W.QWidget()
        self.form = W.QFormLayout(self.inspect_host)
        scroll = W.QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(self.inspect_host)
        self.dock("Inspector", scroll, C.Qt.DockWidgetArea.RightDockWidgetArea)
        self.plot = pg.PlotWidget()
        self.plot.setAccessibleName("Scientific trace and time selection")
        self.plot.setBackground("#101b2c")
        self.plot.showGrid(x=True, y=True, alpha=0.25)
        self.plot.scene().sigMouseClicked.connect(self.plot_clicked)
        self.plot_kind = W.QComboBox()
        self.plot_kind.setAccessibleName("Scientific observable")
        self.plot_kind.addItems(
            [
                "Position x",
                "Velocity x",
                "Position y",
                "Velocity y",
                "Force x",
                "Force y",
                "Acceleration x",
                "Acceleration y",
                "Angle",
                "Angular velocity",
                "Normal impulse",
                "Tangential impulse",
                "Energy",
                "Phase",
                "Momentum x",
                "Contact penetration",
                "Constraint error",
            ]
        )
        self.plot_kind.currentIndexChanged.connect(self.draw_plot)
        self.slider = W.QSlider(C.Qt.Orientation.Horizontal)
        self.slider.setAccessibleName("Saved sample timeline")
        self.slider.valueChanged.connect(self.seek)
        self.timeline = W.QLabel("No run")
        bottom = W.QWidget()
        lay = W.QVBoxLayout(bottom)
        lay.setContentsMargins(5, 5, 5, 5)
        lay.addWidget(self.plot_kind)
        lay.addWidget(self.plot)
        lay.addWidget(self.slider)
        lay.addWidget(self.timeline)
        self.trace_dock = self.dock(
            "Scientific traces / replay", bottom, C.Qt.DockWidgetArea.BottomDockWidgetArea
        )
        self.timer = C.QTimer(self)
        self.timer.setInterval(33)
        self.timer.timeout.connect(self.replay_tick)
        self.cursor = None
        self.actions = {}
        self.bar = self.addToolBar("Experiment")
        for text, fn, key in [
            ("Open", self.open_project, "Ctrl+O"),
            ("Save As", self.save_project, "Ctrl+Shift+S"),
            ("Undo", self.undo, "Ctrl+Z"),
            ("Redo", self.redo, "Ctrl+Y"),
            ("Run", self.start, "F5"),
            ("Pause / resume", self.pause, ""),
            ("Step", self.step, ""),
            ("Cancel", self.cancel, "Esc"),
            ("Reset", self.reset, ""),
            ("Fit", self.canvas.fit, "F"),
        ]:
            self.action(text, fn, key, self.bar)
        self.speed = W.QComboBox()
        self.speed.setAccessibleName("Replay speed multiplier")
        self.speed.addItems(["0.25", "0.5", "1", "2", "4"])
        self.speed.setCurrentText("1")
        self.bar.addWidget(W.QLabel("Replay ×"))
        self.bar.addWidget(self.speed)
        self.addToolBarBreak()
        self.replay_bar = self.addToolBar("Replay and experiments")
        self.action("Play replay", self.play, "Space", self.replay_bar)
        self.action("Compare", self.compare, "", self.replay_bar)
        self.action("Sweep", self.start_sweep, "", self.replay_bar)
        self.action("Load run", self.open_run, "", self.replay_bar)
        self.action("Export", self.export_run, "Ctrl+E", self.replay_bar)
        self.history_box = W.QComboBox()
        self.history_box.setAccessibleName("Run history")
        self.history_box.currentIndexChanged.connect(self.choose_history)
        self.replay_bar.addWidget(self.history_box)
        self.create_bar = self.addToolBar("Scene construction")
        self.action("Add point", lambda: self.add_body("point"), "", self.create_bar)
        self.action("Add circle", lambda: self.add_body("circle"), "", self.create_bar)
        self.action("Add box", lambda: self.add_body("polygon"), "", self.create_bar)
        self.action("Add wall", lambda: self.add_body("segment"), "", self.create_bar)
        self.action("Add spring", self.add_spring, "", self.create_bar)
        self.action("Add pin", self.add_pin, "", self.create_bar)
        self.action("Duplicate", self.duplicate, "Ctrl+D", self.create_bar)
        self.action("Delete", self.delete, "Delete", self.create_bar)
        lab = W.QWidget()
        ll = W.QVBoxLayout(lab)
        self.gallery = W.QComboBox()
        self.gallery.setAccessibleName("Laboratory templates")
        self.catalog = catalogue()
        self.template_ids = {}
        for item in self.catalog:
            template = example(item["id"])
            self.template_ids[template.project_id] = item["id"]
            self.gallery.addItem(lab_icon(template), item["id"], item["id"])
        self.gallery.setCurrentIndex(
            self.gallery.findData(self.template_ids.get(self.project.project_id))
        )
        self.gallery.currentIndexChanged.connect(self.load_template)
        self.lab_text = W.QLabel()
        self.lab_text.setWordWrap(True)
        self.metrics = W.QLabel()
        self.metrics.setWordWrap(True)
        self.metrics.setTextInteractionFlags(C.Qt.TextInteractionFlag.TextSelectableByMouse)
        ll.addWidget(self.gallery)
        ll.addWidget(self.lab_text)
        ll.addWidget(self.metrics)
        help_text = W.QLabel(
            "Choose a lab → edit the inspector → F5 Run → inspect the timeline → Ctrl+E Export. Drag empty canvas to pan; wheel to zoom."
        )
        help_text.setWordWrap(True)
        ll.addWidget(help_text)
        lab_scroll = W.QScrollArea()
        lab_scroll.setWidgetResizable(True)
        lab_scroll.setWidget(lab)
        self.dock("Guided laboratory", lab_scroll, C.Qt.DockWidgetArea.RightDockWidgetArea)
        self.statusBar().showMessage("Local CPU simulation · ready")
        self.refresh()
        self.resizeDocks([self.trace_dock], [240], C.Qt.Orientation.Vertical)

    def dock(self, title, widget, side):
        d = W.QDockWidget(title, self)
        d.setObjectName(title)
        d.setWidget(widget)
        self.addDockWidget(side, d)
        return d

    def action(self, text, fn, shortcut, bar):
        a = G.QAction(text, self)
        if shortcut:
            a.setShortcut(shortcut)
        a.triggered.connect(lambda checked=False: fn())
        bar.addAction(a)
        widget = bar.widgetForAction(a)
        if widget is not None:
            widget.setAccessibleName(text)
        self.actions[text] = a
        return a

    def notify(self, msg):
        self.statusBar().showMessage(str(msg), 15000)

    def controls(self):
        running = self.thread is not None
        fixed = self.project.solver.method not in ("RK45", "DOP853")
        point = self.project.backend == "point"
        for key in [
            "Open",
            "Save As",
            "Undo",
            "Redo",
            "Run",
            "Add point",
            "Add circle",
            "Add box",
            "Add wall",
            "Add spring",
            "Add pin",
            "Duplicate",
            "Delete",
            "Sweep",
            "Load run",
        ]:
            self.actions[key].setEnabled(not running)
        self.actions["Pause / resume"].setEnabled(
            running and fixed and isinstance(self.control, RunControl)
        )
        self.actions["Step"].setEnabled(
            running and fixed and isinstance(self.control, RunControl) and self.control.paused
        )
        self.actions["Cancel"].setEnabled(running)
        self.actions["Add point"].setEnabled(not running and point)
        self.actions["Add spring"].setEnabled(not running and point)
        for key in ["Add circle", "Add box", "Add wall", "Add pin"]:
            self.actions[key].setEnabled(not running and not point)
        self.gallery.setEnabled(not running)
        self.inspect_host.setEnabled(not running)
        self.actions["Play replay"].setEnabled(not running and self.run is not None)
        self.actions["Compare"].setEnabled(not running and len(self.history) > 1)
        self.actions["Export"].setEnabled(not running and self.run is not None)
        self.actions["Reset"].setEnabled(not running)
        self.actions["Undo"].setEnabled(not running and bool(self.undo_stack))
        self.actions["Redo"].setEnabled(not running and bool(self.redo_stack))
        self.history_box.setEnabled(not running)

    def refresh(self):
        self.gallery.blockSignals(True)
        self.gallery.setCurrentIndex(
            self.gallery.findData(self.template_ids.get(self.project.project_id))
        )
        self.gallery.blockSignals(False)
        self.tree.blockSignals(True)
        self.tree.clear()
        for group in ["bodies", "forces", "constraints", "probes"]:
            parent = W.QTreeWidgetItem([group.capitalize()])
            self.tree.addTopLevelItem(parent)
            for x in getattr(self.project, group):
                child = W.QTreeWidgetItem([x.id])
                child.setData(0, C.Qt.ItemDataRole.UserRole, [group, x.id])
                parent.addChild(child)
            parent.setExpanded(True)
        for group in ["solver", "world", "display"]:
            child = W.QTreeWidgetItem([group.capitalize()])
            child.setData(0, C.Qt.ItemDataRole.UserRole, [group, None])
            self.tree.addTopLevelItem(child)
        self.tree.blockSignals(False)
        if self.selected_group:
            self.select_entity(self.selected_group, self.selected)
        else:
            self.inspect(None, None)
        self.show_initial(fit=True)
        template_id = self.template_ids.get(self.project.project_id)
        meta = next((x for x in self.catalog if x["id"] == template_id), None)
        self.lab_text.setText(
            f"{self.project.title}\n{self.project.backend} · {self.project.solver.method} · dt={self.project.solver.dt:g}\n"
            + (
                f"{meta['equation']}\n{meta['experiment']}\nPrediction: {meta['prediction']}"
                if meta
                else "Custom experiment"
            )
        )
        if self.run is None:
            self.metrics.clear()
            self.plot.clear()
            self.timeline.setText("No active run")
        self.controls()

    def show_initial(self, fit=False):
        b = sorted(self.project.bodies, key=lambda x: x.id)
        self.canvas.update_state(
            self.project,
            [x.position for x in b],
            [x.velocity for x in b],
            None if self.project.backend == "point" else [x.angle for x in b],
            fit=fit,
        )

    def select_body(self, id):
        self.select_entity("bodies", id)

    def select_entity(self, group, id):
        it = W.QTreeWidgetItemIterator(self.tree)
        while it.value():
            item = it.value()
            if item.data(0, C.Qt.ItemDataRole.UserRole) == [group, id]:
                self.tree.setCurrentItem(item)
                self.inspect(item, None)
                return
            it += 1
        self.selected = None
        self.selected_group = None
        self.inspect(None, None)

    def inspect(self, item, old):
        while self.form.rowCount():
            self.form.removeRow(0)
        data = item.data(0, C.Qt.ItemDataRole.UserRole) if item else None
        if not data:
            self.selected = None
            self.selected_group = None
            return
        group, id = data
        self.selected_group = group
        self.selected = id
        self.canvas.selection = id
        self.canvas.update()
        obj = getattr(self.project, group)
        obj = next((x for x in obj if x.id == id), None) if id else obj
        if obj is None:
            return
        for key, value in obj.model_dump(mode="json").items():
            if key in ("id", "kind", "type"):
                continue
            label = {
                "mass": "mass (kg)",
                "position": "position (m)",
                "velocity": "velocity (m/s)",
                "angle": "angle (rad)",
                "angular_velocity": "angular velocity (rad/s)",
                "dt": "dt (s)",
                "k": "k (N/m)",
                "c": "drag coefficient",
            }.get(key, key)
            if self.project.units == "dimensionless":
                label = label.split(" (")[0] + (" (normalized)" if " (" in label else "")
            edit = W.QLineEdit(json.dumps(value))
            edit.setAccessibleName(label)
            edit.setObjectName("field_" + key)
            edit.editingFinished.connect(
                lambda k=key, e=edit, g=group, i=id: self.edit_field(g, i, k, e.text())
            )
            self.form.addRow(label, edit)
        if self.run is not None:
            self.draw_plot()

    def edit_field(self, group, id, key, text):
        if self.thread is not None:
            return
        try:
            value = json.loads(text)
            data = self.project.model_dump(mode="json")
            target = next(x for x in data[group] if x["id"] == id) if id else data[group]
            if target[key] == value:
                return
            target[key] = value
            self.apply(data)
        except (ValueError, KeyError, StopIteration) as e:
            self.notify(f"Invalid edit: {e}")

    def apply(self, data):
        data["revision"] = self.project.revision + 1
        try:
            p = Project.model_validate(data)
        except ValueError as e:
            self.notify(f"Invalid edit: {e}")
            return False
        self.undo_stack.append(self.project)
        self.redo_stack.clear()
        self.project = p
        self.run = None
        self.stop_replay()
        self.refresh()
        return True

    def undo(self):
        if self.undo_stack and self.thread is None:
            self.redo_stack.append(self.project)
            self.project = self.undo_stack.pop()
            self.run = None
            self.refresh()

    def redo(self):
        if self.redo_stack and self.thread is None:
            self.undo_stack.append(self.project)
            self.project = self.redo_stack.pop()
            self.run = None
            self.refresh()

    def unique(self, prefix):
        ids = {
            x.id
            for group in ["bodies", "forces", "constraints", "probes"]
            for x in getattr(self.project, group)
        }
        i = 1
        while prefix + str(i) in ids:
            i += 1
        return prefix + str(i)

    def add_body(self, kind):
        data = self.project.model_dump(mode="json")
        id = self.unique("body")
        x = max(b.position[0] for b in self.project.bodies) + 2.0
        body = {
            "id": id,
            "kind": "point" if kind == "point" else "static" if kind == "segment" else "dynamic",
            "position": [x, 0.0],
            "velocity": [0.0, 0.0],
        }
        if kind == "point":
            body["mass"] = 1.0
        else:
            body.update(angle=0.0, angular_velocity=0.0)
            if kind != "segment":
                body["mass"] = 1.0
            body["geometry"] = (
                {"type": "circle", "radius": 0.4}
                if kind == "circle"
                else {"type": "segment", "a": [-1.0, 0.0], "b": [1.0, 0.0], "radius": 0.1}
                if kind == "segment"
                else {
                    "type": "polygon",
                    "vertices": [[-0.4, -0.4], [0.4, -0.4], [0.4, 0.4], [-0.4, 0.4]],
                }
            )
        data["bodies"].append(body)
        self.selected_group = "bodies"
        self.selected = id
        self.apply(data)

    def add_spring(self):
        body = self.selected if self.selected_group == "bodies" else self.project.bodies[0].id
        id = self.unique("spring")
        data = self.project.model_dump(mode="json")
        data["forces"].append(
            {
                "id": id,
                "type": "spring_anchor",
                "body": body,
                "anchor": [0.0, 0.0],
                "k": 4.0,
                "rest_length": 0.0,
            }
        )
        self.selected_group = "forces"
        self.selected = id
        self.apply(data)

    def add_pin(self):
        b = next(
            (x for x in self.project.bodies if x.id == self.selected and x.kind == "dynamic"), None
        )
        if b is None:
            self.notify("Select a dynamic body first")
            return
        id = self.unique("pin")
        data = self.project.model_dump(mode="json")
        data["constraints"].append(
            {
                "id": id,
                "type": "pin",
                "body": b.id,
                "anchor": [0.0, 0.0],
                "other_anchor": [0.0, 0.0],
                "distance": math.hypot(*b.position),
            }
        )
        self.selected_group = "constraints"
        self.selected = id
        self.apply(data)

    def duplicate(self):
        if self.selected_group not in ("bodies", "forces", "constraints", "probes"):
            return
        data = self.project.model_dump(mode="json")
        group = self.selected_group
        x = next((x.copy() for x in data[group] if x["id"] == self.selected), None)
        if x is None:
            return
        x["id"] = self.unique("copy")
        if group == "bodies":
            x["position"] = [x["position"][0] + 2.0, x["position"][1]]
        data[group].append(x)
        self.selected = x["id"]
        self.apply(data)

    def delete(self):
        if self.selected_group not in ("bodies", "forces", "constraints", "probes"):
            return
        data = self.project.model_dump(mode="json")
        group = self.selected_group
        id = self.selected
        if group == "bodies":
            if len(data["bodies"]) == 1:
                self.notify("At least one body is required")
                return
            linked = [
                x
                for g in ("forces", "constraints", "probes")
                for x in data[g]
                if id in (x.get("body"), x.get("other"))
            ]
            if (
                linked
                and W.QMessageBox.question(
                    self, "Delete references", f"Delete {len(linked)} linked entities atomically?"
                )
                != W.QMessageBox.StandardButton.Yes
            ):
                return
            for g in ("forces", "constraints", "probes"):
                data[g] = [x for x in data[g] if x not in linked]
        data[group] = [x for x in data[group] if x["id"] != id]
        self.selected = None
        self.selected_group = None
        self.apply(data)

    def replace_project(self, p):
        self.undo_stack.append(self.project)
        self.redo_stack.clear()
        self.project = p
        self.run = None
        self.stop_replay()
        self.selected = None
        self.selected_group = None
        self.refresh()

    def load_template(self):
        if self.thread is None and self.gallery.currentData() is not None:
            self.replace_project(example(self.gallery.currentData()))

    def open_project(self):
        path, _ = W.QFileDialog.getOpenFileName(
            self, "Open experiment", "", "Physics JSON (*.json)"
        )
        if path:
            try:
                self.replace_project(load_project(path))
            except (SimulationError, OSError, ValueError, RuntimeError) as e:
                self.notify(e)

    def save_project(self):
        path, _ = W.QFileDialog.getSaveFileName(
            self,
            "Save experiment",
            self.project.project_id + ".aphys.json",
            "Physics JSON (*.json)",
        )
        if path:
            try:
                atomic_bytes(Path(path), canonical(self.project))
                self.notify("Project saved")
            except OSError as e:
                self.notify(e)

    def launch(self, task, success, control):
        if self.thread is not None:
            return
        self.stop_replay()
        self.control = control
        self.thread = C.QThread(self)
        self.worker = Worker(task)
        self.worker.moveToThread(self.thread)
        self.thread.started.connect(self.worker.run)
        self.worker.progress.connect(self.progress)
        self.worker.success.connect(success)
        self.worker.failed.connect(self.notify)
        self.worker.finished.connect(self.thread.quit, C.Qt.ConnectionType.DirectConnection)
        self.worker.finished.connect(self.worker.deleteLater)
        self.thread.finished.connect(self.done)
        self.thread.start()
        self.controls()

    def start(self):
        if self.thread is not None:
            return
        scene = Project.model_validate(self.project.model_dump())
        control = CancelToken() if scene.solver.method in ("RK45", "DOP853") else RunControl()

        def task(cb):
            result = simulate(
                scene, output_dir=self.workspace, on_progress=cb, cancel_token=control
            )
            return result, self.workspace / result.run_id

        self.launch(task, self.accept_run, control)
        self.notify("Simulation running")

    @C.Slot(int, object)
    def progress(self, i, y):
        self.canvas.update_state(self.project, y[0], y[1], t=i * self.project.solver.dt)
        self.notify(f"Simulating tick {i}/{self.project.solver.steps}")

    def pause(self):
        if isinstance(self.control, RunControl):
            if self.control.paused:
                self.control.resume()
            else:
                self.control.pause()
            self.controls()

    def step(self):
        if isinstance(self.control, RunControl) and self.control.paused:
            self.control.single_step()

    def cancel(self):
        if self.control:
            self.control.cancel()

    def done(self):
        thread = self.thread
        self.thread = None
        self.worker = None
        self.control = None
        if thread:
            thread.deleteLater()
        self.controls()
        if self.closing:
            self.close()

    @C.Slot(object)
    def accept_run(self, pair):
        run, path = pair
        self.history.append((run, path))
        self.history_box.blockSignals(True)
        self.history_box.addItem(f"{self.project.title} · {run.status} · {Path(path).name[:8]}")
        self.history_box.setCurrentIndex(len(self.history) - 1)
        self.history_box.blockSignals(False)
        self.display_run(run)
        self.notify(f"{run.status}: {path}")

    def display_run(self, run):
        self.run = run
        self.contact_index = {}
        for raw in run.events:
            event = json.loads(raw)
            if event["kind"] == "contact_impulse":
                index = int(np.searchsorted(run.time, event["time_s"], side="left"))
                if index < len(run.time):
                    self.contact_index.setdefault(index, []).append(event)
        self.project = Project.model_validate_json(run.config.project_bytes)
        self.refresh()
        self.slider.blockSignals(True)
        self.slider.setRange(0, len(run.time) - 1)
        self.slider.setValue(0)
        self.slider.blockSignals(False)
        m = analyze(run, ["period", "energy", "work"])
        period = m["period"].get("value")
        self.metrics.setText(
            f"{run.status} · {len(run.time)} samples\nPeriod: {period:.6g}"
            if period is not None
            else f"{run.status} · {len(run.time)} samples\nPeriod: unavailable"
        )
        self.metrics.setText(
            self.metrics.text()
            + f"\nEnergy: {run.energy[0]:.6g} → {run.energy[-1]:.6g}\nWork residual: {m['work'].get('residual', 'unavailable')}"
        )
        if self.template_ids.get(self.project.project_id) == "coupled":
            mode_info = analyze(run, ["modes"])["modes"]
            if mode_info["support"] == "supported":
                frequencies = ", ".join(f"{w:.4g}" for w in mode_info["angular_frequencies"])
                self.metrics.setText(
                    self.metrics.text() + f"\nModal angular frequencies: {frequencies}"
                )
        if (
            self.template_ids.get(self.project.project_id) == "spring"
            and len(self.project.bodies) == 1
        ):
            body = self.project.bodies[0]
            springs = [f for f in self.project.forces if f.type == "spring_anchor"]
            if (
                len(springs) == 1
                and springs[0].k > 0
                and springs[0].rest_length == 0
                and springs[0].damping == 0
                and len(self.project.forces) == 1
            ):
                expected = 2 * math.pi * math.sqrt(body.mass / springs[0].k)
                self.metrics.setText(self.metrics.text() + f"\nPredicted period: {expected:.6g}")
        self.draw_plot()
        self.seek(0, fit=True)
        self.controls()

    def choose_history(self, i):
        if 0 <= i < len(self.history) and self.thread is None:
            self.display_run(self.history[i][0])

    def open_run(self):
        path = W.QFileDialog.getExistingDirectory(self, "Open sealed run")
        if path:
            try:
                self.accept_run((load_run(path), Path(path)))
            except (SimulationError, OSError, ValueError, RuntimeError) as e:
                self.notify(e)

    def reset(self):
        self.stop_replay()
        if self.run is not None:
            self.slider.setValue(0)
            self.seek(0)
        else:
            self.show_initial(fit=True)

    def draw_plot(self):
        self.plot.clear()
        self.cursor = None
        if self.run is None:
            return
        r = self.run
        i = r.config.index.get(self.selected, 0)
        name = self.plot_kind.currentText()
        unit = "1" if self.project.units == "dimensionless" else None
        x = r.time
        y = None
        xl = "Time (s)"
        yl = name
        if name == "Position x":
            y = r.position[:, i, 0]
            yl = "x (m)"
        elif name == "Velocity x":
            y = r.velocity[:, i, 0]
            yl = "vx (m/s)"
        elif name in (
            "Position y",
            "Velocity y",
            "Force x",
            "Force y",
            "Acceleration x",
            "Acceleration y",
            "Angle",
            "Angular velocity",
        ):
            quantity = {"Angle": "angle", "Angular velocity": "omega"}.get(
                name, name.lower().replace(" ", ".")
            )
            try:
                y, units = observable(r, r.config.body_ids[i], quantity)
                yl = f"{name} ({units})"
            except SimulationError as exc:
                self.notify(exc)
        elif name in ("Normal impulse", "Tangential impulse") and r.angle is not None:
            rows = impulse_history(r, r.config.body_ids[i])
            x = np.asarray([row["time"] for row in rows])
            key = "normal" if name == "Normal impulse" else "tangent"
            y = np.asarray([row[key] for row in rows])
            yl = f"{name} (N s, per contact step)"
        elif name == "Energy":
            y = r.energy
            yl = "Energy (J)"
        elif name == "Phase":
            x = r.position[:, i, 0]
            y = r.velocity[:, i, 0]
            xl = "x (m)"
            yl = "vx (m/s)"
        elif name == "Momentum x":
            y = r.momentum[:, 0]
            yl = "px (kg m/s)"
        elif name == "Contact penetration":
            y = r.penetration
            yl = "Penetration (m)"
        elif (
            name == "Constraint error"
            and r.constraint_error is not None
            and r.constraint_error.shape[1]
        ):
            y = r.constraint_error.max(axis=1)
            yl = "Max residual (m)"
        self.plot.setLabel("bottom", xl if not unit else "Normalized " + xl.split(" (")[0])
        self.plot.setLabel("left", yl if not unit else "Normalized " + yl.split(" (")[0])
        if y is None:
            self.notify("Quantity unavailable for this run")
            return
        xx, yy = minmax_envelope(x, y)
        if name.endswith("impulse"):
            self.plot.plot(xx, yy, pen=None, symbol="o", symbolSize=4, symbolBrush="#58dce5")
        else:
            self.plot.plot(xx, yy, pen=pg.mkPen("#58dce5", width=2))
        if name != "Phase":
            index = min(self.slider.value(), len(r.time) - 1)
            self.cursor = pg.InfiniteLine(
                pos=float(r.time[index]), angle=90, movable=False, pen=pg.mkPen("#ffba63", width=1)
            )
            self.plot.addItem(self.cursor)
            events = [json.loads(e) for e in r.events]
            for e in [
                e
                for e in events
                if e["kind"] == "floor_crossing" or e["payload"].get("first_contact")
            ][:100]:
                self.plot.addItem(
                    pg.InfiniteLine(
                        pos=e["time_s"],
                        angle=90,
                        pen=pg.mkPen("#8797ad", style=C.Qt.PenStyle.DashLine),
                    )
                )
        self.plot.enableAutoRange()

    def plot_clicked(self, event):
        if self.run is None or self.plot_kind.currentText() == "Phase":
            return
        t = self.plot.getViewBox().mapSceneToView(event.scenePos()).x()
        i = int(np.clip(np.searchsorted(self.run.time, t), 0, len(self.run.time) - 1))
        self.slider.setValue(i)

    def seek(self, i, fit=False):
        if self.run is None:
            return
        r = self.run
        t = float(r.time[i])
        self.canvas.update_state(
            self.project,
            r.position[i],
            r.velocity[i],
            None if r.angle is None else r.angle[i],
            t=t,
            trails=r.position if fit else r.position[: i + 1],
            fit=fit,
            contacts=self.contact_index.get(i, [])[:100],
        )
        self.timeline.setText(
            f"Replay · {t:.4f} / {r.time[-1]:.4f} {'s' if self.project.units == 'SI' else '(normalized)'} · {r.status}"
            + (" · causal saved contact state" if r.angle is not None else "")
        )
        if self.cursor is not None:
            self.cursor.setValue(t)

    def play(self):
        if self.run is None:
            return
        if self.playing:
            self.stop_replay()
            return
        if self.slider.value() == len(self.run.time) - 1:
            self.slider.setValue(0)
        self.play_origin = float(self.run.time[self.slider.value()])
        self.wall_origin = time.monotonic()
        self.playing = True
        self.timer.start()
        self.actions["Play replay"].setText("Pause replay")

    def stop_replay(self):
        self.playing = False
        self.timer.stop()
        if "Play replay" in self.actions:
            self.actions["Play replay"].setText("Play replay")

    def replay_tick(self):
        r = self.run
        if r is None:
            self.stop_replay()
            return
        t = min(
            r.time[-1],
            self.play_origin
            + (time.monotonic() - self.wall_origin) * float(self.speed.currentText()),
        )
        i, q, v, a = replay_state(r, t)
        self.slider.blockSignals(True)
        self.slider.setValue(i)
        self.slider.blockSignals(False)
        self.canvas.update_state(
            self.project,
            q,
            v,
            a,
            t=t,
            trails=r.position[: i + 1],
            contacts=self.contact_index.get(i, [])[:100],
        )
        self.timeline.setText(
            f"Replay · {t:.4f} / {r.time[-1]:.4f} {'s' if self.project.units == 'SI' else '(normalized)'} · {r.status}"
            + (" · causal sample" if a is not None else "")
        )
        if self.cursor is not None:
            self.cursor.setValue(t)
        if t >= r.time[-1]:
            self.stop_replay()

    def export_run(self):
        if self.run is None or self.thread is not None:
            return
        from .exports import FORMATS, export

        fmt, ok = W.QInputDialog.getItem(self, "Export run", "Format", list(FORMATS), 0, False)
        if not ok:
            return
        path, _ = W.QFileDialog.getSaveFileName(
            self, "Export artifact", "experiment." + fmt, "*." + fmt
        )
        if not path:
            return
        run = self.run
        token = CancelToken()
        options = {"cancel_token": token} if fmt == "mp4" else {}
        if fmt in ("svg", "png"):
            view, ok = W.QInputDialog.getItem(
                self,
                "Scientific view",
                "Export view",
                [
                    "scene",
                    "energy",
                    "phase",
                    "position",
                    "velocity",
                    "momentum",
                    "contact",
                    "constraints",
                    "plate",
                ],
                0,
                False,
            )
            if not ok:
                return
            options["view"] = view
            options["time_s"] = float(run.time[self.slider.value()])
        self.launch(lambda cb: export(run, fmt, path, **options), self.export_finished, token)

    @C.Slot(object)
    def export_finished(self, result):
        self.notify("Export complete: " + result["format"])

    def compare(self):
        try:
            a, b = self.history[-2][0], self.history[-1][0]
            m = compare_runs(a, b)
            dialog = W.QDialog(self)
            dialog.setWindowTitle("Scientific run comparison")
            layout = W.QVBoxLayout(dialog)
            graph = pg.PlotWidget()
            graph.addLegend()
            graph.setLabel("bottom", "Time")
            graph.setLabel("left", "Position x", units=m["units"])
            graph.plot(a.time, a.position[:, 0, 0], pen=pg.mkPen("#58dce5", width=2), name="Run A")
            graph.plot(b.time, b.position[:, 0, 0], pen=pg.mkPen("#ffba63", width=2), name="Run B")
            layout.addWidget(graph)
            summary = W.QLabel(json.dumps(m, indent=2))
            summary.setTextInteractionFlags(C.Qt.TextInteractionFlag.TextSelectableByMouse)
            layout.addWidget(summary)
            dialog.resize(780, 520)
            dialog.exec()
        except (SimulationError, OSError, ValueError, RuntimeError) as e:
            self.notify(e)

    def start_sweep(self):
        path, ok = W.QInputDialog.getText(self, "Parameter sweep", "Stable path, e.g. forces.s1.k")
        if not ok:
            return
        vals, ok = W.QInputDialog.getText(
            self, "Sweep values", "Comma-separated finite numbers", text="1,4,9"
        )
        if not ok:
            return
        try:
            values = [float(v) for v in vals.split(",")]
        except ValueError as e:
            self.notify(e)
            return
        scene = Project.model_validate(self.project.model_dump())
        token = CancelToken()
        self.launch(
            lambda cb: sweep(scene, path, values, self.workspace, token), self.show_sweep, token
        )

    @C.Slot(object)
    def show_sweep(self, result):
        dialog = W.QDialog(self)
        dialog.setWindowTitle("Sweep results")
        lay = W.QVBoxLayout(dialog)
        table = W.QTableWidget(len(result["rows"]), 4)
        table.setHorizontalHeaderLabels(["Value", "Status", "Period", "Reason"])
        for i, row in enumerate(result["rows"]):
            for j, value in enumerate(
                [
                    row["value"],
                    row["status"],
                    row.get("metrics", {}).get("period", {}).get("value"),
                    row.get("reason"),
                ]
            ):
                table.setItem(i, j, W.QTableWidgetItem(str(value if value is not None else "—")))
        lay.addWidget(table)
        points = [
            (row["value"], row.get("metrics", {}).get("period", {}).get("value"))
            for row in result["rows"]
            if row["status"] == "COMPLETED"
        ]
        points = [(x, y) for x, y in points if y is not None]
        if points:
            graph = pg.PlotWidget()
            graph.setLabel("bottom", result["parameter"])
            graph.setLabel("left", "Estimated period")
            graph.plot([x for x, y in points], [y for x, y in points], pen=None, symbol="o")
            lay.addWidget(graph)
        lay.addWidget(W.QLabel(str(result.get("path", ""))))
        dialog.resize(720, 350)
        dialog.exec()

    def closeEvent(self, event):
        if self.thread is not None:
            self.closing = True
            self.cancel()
            event.ignore()
            self.notify("Cancelling active worker before close")
        else:
            self.stop_replay()
            event.accept()


def main(path=None, *, smoke=False):
    app = W.QApplication.instance() or W.QApplication([])
    app.setApplicationName("AetherPhysics")
    app.setStyle("Fusion")
    w = Studio(load_project(path) if path else None)
    w.show()
    w.canvas.fit()
    if smoke:

        def finish_smoke():
            ok = w.isVisible() and w.canvas.width() > 0 and w.canvas.height() > 0
            w.close()
            app.exit(0 if ok else 4)

        C.QTimer.singleShot(200, finish_smoke)
    return app.exec()
