"""Shared planar scene primitives and world/screen transform (CPU only)."""

import math
from dataclasses import dataclass

import numpy as np

from .contracts import AnchorSpring, Circle, PairSpring, Polygon, Segment


@dataclass(frozen=True)
class Camera:
    cx: float
    cy: float
    scale: float
    width: float
    height: float

    def project(self, x, y):
        return self.width / 2 + (x - self.cx) * self.scale, self.height / 2 - (
            y - self.cy
        ) * self.scale

    def inverse(self, x, y):
        return self.cx + (x - self.width / 2) / self.scale, self.cy - (
            y - self.height / 2
        ) / self.scale


COLORS = ("#47a8bd", "#ebac58", "#c28fe0", "#5abf91", "#dc7285", "#8ba4d7")
PALETTES = {
    "laboratory": {
        "background": "#101b2c",
        "panel": "#162438",
        "grid": "#29394d",
        "axis": "#9faec2",
        "text": "#e6edf7",
        "force": "#ffba63",
        "velocity": "#58dce5",
        "spring": "#a8b7c8",
    },
    "publication": {
        "background": "#ffffff",
        "panel": "#f2f5f8",
        "grid": "#dce4ec",
        "axis": "#526174",
        "text": "#172339",
        "force": "#ab5900",
        "velocity": "#007d93",
        "spring": "#516477",
    },
}


def rotate(point, angle):
    x, y = point
    c, s = math.cos(angle), math.sin(angle)
    return np.array([c * x - s * y, s * x + c * y])


def primitives(project, q, angles=None):
    """Geometry primitives, true world coordinates; point radius is display-only."""
    bodies = sorted(project.bodies, key=lambda x: x.id)
    pos = {b.id: np.asarray(q[i]) for i, b in enumerate(bodies)}
    ang = {
        b.id: float(angles[i]) if angles is not None else getattr(b, "angle", 0.0)
        for i, b in enumerate(bodies)
    }
    result = []
    for i, b in enumerate(bodies):
        center = pos[b.id]
        color = COLORS[i % len(COLORS)]
        geom = getattr(b, "geometry", None)
        if isinstance(geom, Segment):
            result.append(
                {
                    "kind": "segment",
                    "id": b.id,
                    "a": center + rotate(geom.a, ang[b.id]),
                    "b": center + rotate(geom.b, ang[b.id]),
                    "radius": geom.radius,
                    "color": color,
                }
            )
        elif isinstance(geom, Polygon):
            result.append(
                {
                    "kind": "polygon",
                    "id": b.id,
                    "vertices": np.array([center + rotate(v, ang[b.id]) for v in geom.vertices]),
                    "center": center,
                    "color": color,
                }
            )
        else:
            result.append(
                {
                    "kind": "circle" if isinstance(geom, Circle) else "point",
                    "id": b.id,
                    "center": center,
                    "radius": geom.radius if isinstance(geom, Circle) else 0.05,
                    "angle": ang[b.id],
                    "color": color,
                }
            )
    for f in project.forces:
        if isinstance(f, AnchorSpring):
            result.append(
                {"kind": "spring", "a": np.asarray(f.anchor), "b": pos[f.body], "id": f.id}
            )
        elif isinstance(f, PairSpring):
            result.append({"kind": "spring", "a": pos[f.other], "b": pos[f.body], "id": f.id})
    for j in project.constraints:
        a = pos[j.body] + rotate(j.anchor, ang[j.body])
        b = (
            pos[j.other] + rotate(j.other_anchor, ang[j.other])
            if j.other
            else np.asarray(j.other_anchor)
        )
        result.append({"kind": "joint", "a": a, "b": b, "id": j.id})
        if j.type == "pivot":
            result.append({"kind": "joint", "a": pos[j.body], "b": a, "id": j.id + "-lever"})
            if j.other:
                result.append(
                    {"kind": "joint", "a": pos[j.other], "b": b, "id": j.id + "-other-lever"}
                )
    if project.world.floor is not None:
        result.append({"kind": "floor", "y": project.world.floor, "id": "floor"})
    return result


def spring_polyline(a, b, turns=12):
    a, b = np.asarray(a), np.asarray(b)
    d = b - a
    length = np.linalg.norm(d)
    if length == 0:
        return np.stack((a, b))
    n = np.array([-d[1], d[0]]) / length
    t = np.linspace(0, 1, turns * 2 + 2)
    offsets = np.zeros(len(t))
    offsets[1:-1:2] = min(0.08, length * 0.04)
    offsets[2:-1:2] = -min(0.08, length * 0.04)
    return a + t[:, None] * d + offsets[:, None] * n


def bounds(project, q, angles=None, trajectory=None):
    pts = [np.asarray(q).reshape(-1, 2)]
    if trajectory is not None:
        # Include swept geometry, not only body centers; rotations cannot crop a corner.
        low, high = trajectory.min(axis=0), trajectory.max(axis=0)
        for i, b in enumerate(sorted(project.bodies, key=lambda x: x.id)):
            if b.kind == "static":
                continue
            g = getattr(b, "geometry", None)
            radius = (
                g.radius
                if isinstance(g, Circle)
                else max(np.linalg.norm(v) for v in g.vertices)
                if isinstance(g, Polygon)
                else max(np.linalg.norm(g.a), np.linalg.norm(g.b)) + g.radius
                if isinstance(g, Segment)
                else 0.05
            )
            pts.append(np.stack((low[i] - radius, high[i] + radius)))
    for item in primitives(project, q, angles):
        if item["kind"] in ("circle", "point"):
            pts.extend(
                [item["center"][None, :] - item["radius"], item["center"][None, :] + item["radius"]]
            )
        elif item["kind"] == "polygon":
            pts.append(item["vertices"])
        elif item["kind"] in ("segment", "joint", "spring"):
            pts.append(np.stack((item["a"], item["b"])))
        elif item["kind"] == "floor":
            pts.append(np.array([[0.0, item["y"]]]))
    p = np.concatenate(pts)
    lo, hi = p.min(axis=0), p.max(axis=0)
    return (lo + hi) / 2, np.maximum(hi - lo, 0.5) * 1.25


def replay_state(run, t):
    """Smooth interpolation for point models; causal saved sample for contact models."""
    t = float(np.clip(t, run.time[0], run.time[-1]))
    i = int(np.searchsorted(run.time, t, side="right") - 1)
    if run.angle is not None or i == len(run.time) - 1:
        return i, run.position[i], run.velocity[i], None if run.angle is None else run.angle[i]
    alpha = (t - run.time[i]) / (run.time[i + 1] - run.time[i])
    return (
        i,
        (1 - alpha) * run.position[i] + alpha * run.position[i + 1],
        (1 - alpha) * run.velocity[i] + alpha * run.velocity[i + 1],
        None,
    )


def minmax_envelope(x, y, max_points=2000):
    if len(x) <= max_points:
        return x, y
    indices = []
    for chunk in np.array_split(np.arange(len(x)), max(1, max_points // 2)):
        v = y[chunk]
        indices.extend(sorted({int(chunk[np.argmin(v)]), int(chunk[np.argmax(v)])}))
    return x[indices], y[indices]
