"""Planar contact adapter. Pymunk contacts are approximate, not CCD."""

from __future__ import annotations

import json
import math

import numpy as np

from .contracts import Circle, Polygon, Project, Segment, SimulationError, canonical
from .core import RunControl, RunRecord, immutable

MAX_EVENTS = 200000


def impulse_oracle(inv_ma, inv_mb, inv_ia, inv_ib, ra, rb, va, vb, wa, wb, normal, e):
    """Single isolated frictionless impact using inverse masses and inertias."""
    n = np.asarray(normal, dtype=float)
    if (
        n.shape != (2,)
        or not np.isfinite(n).all()
        or abs(np.linalg.norm(n) - 1) > 1e-10
        or not 0 <= e <= 1
    ):
        raise ValueError("invalid impact normal or restitution")
    ra, rb = np.asarray(ra), np.asarray(rb)

    def cross(a, b):
        return a[0] * b[1] - a[1] * b[0]

    def perp(a):
        return np.array([-a[1], a[0]])

    vn = float(np.dot(np.asarray(vb) + wb * perp(rb) - np.asarray(va) - wa * perp(ra), n))
    if vn >= 0:
        return 0.0
    den = inv_ma + inv_mb + inv_ia * cross(ra, n) ** 2 + inv_ib * cross(rb, n) ** 2
    if den <= 0:
        raise SimulationError("UNSUPPORTED_MODEL", "immovable contact pair")
    return -(1 + e) * vn / den


def polygon_centroid(vertices):
    v = np.asarray(vertices)
    w = np.roll(v, -1, axis=0)
    cross = v[:, 0] * w[:, 1] - v[:, 1] * w[:, 0]
    return np.sum((v + w) * cross[:, None], axis=0) / (3 * np.sum(cross))


def geometry_scales(g):
    if isinstance(g, Circle):
        return g.radius, g.radius
    if isinstance(g, Segment):
        return g.radius, max(math.hypot(*g.a), math.hypot(*g.b)) + g.radius
    v = np.asarray(g.vertices)
    e = np.roll(v, -1, axis=0) - v
    normals = np.stack((-e[:, 1], e[:, 0]), axis=1) / np.linalg.norm(e, axis=1)[:, None]
    return float(np.min(np.ptp(v @ normals.T, axis=0))) / 2, float(
        np.max(np.linalg.norm(v, axis=1))
    )


def run_rigid(config, on_progress=None, cancel_token=None, sample_sink=None):
    try:
        import pymunk as pm
    except ImportError as e:
        raise SimulationError("DEPENDENCY_UNAVAILABLE", "install aetherphysics[rigid]") from e
    project = Project.model_validate_json(config.project_bytes)
    s = project.solver
    space = pm.Space(threaded=False)
    space.gravity = tuple(project.world.gravity)
    space.iterations = s.iterations
    space.damping = 1.0
    space.sleep_time_threshold = float("inf")
    space.collision_slop = s.collision_slop
    specs = sorted(project.bodies, key=lambda x: x.id)
    bodies = {}
    shapes = {}
    inertias = []
    radii = []
    features = []
    kind = {"dynamic": pm.Body.DYNAMIC, "static": pm.Body.STATIC, "kinematic": pm.Body.KINEMATIC}
    for b in specs:
        g = b.geometry
        feature, radius = geometry_scales(g)
        if feature <= 0 or not np.isfinite([feature, radius]).all():
            raise SimulationError("INVALID_SCHEMA", "invalid contact feature")
        features.append(feature)
        radii.append(radius)
        if b.kind == "dynamic":
            if b.inertia is not None:
                inertia = b.inertia
            elif isinstance(g, Circle):
                inertia = pm.moment_for_circle(b.mass, 0, g.radius)
            elif isinstance(g, Polygon):
                if np.linalg.norm(polygon_centroid(g.vertices)) > 1e-8 * radius:
                    raise SimulationError(
                        "INVALID_SCHEMA", "shape-derived inertia requires polygon centroid at COM"
                    )
                inertia = pm.moment_for_poly(b.mass, [tuple(v) for v in g.vertices])
            else:
                raise SimulationError("UNSUPPORTED_MODEL", "dynamic segment")
            if not np.isfinite(inertia) or inertia <= 0:
                raise SimulationError("INVALID_SCHEMA", "invalid inertia")
            body = pm.Body(b.mass, inertia)
        else:
            body = pm.Body(body_type=kind[b.kind])
            inertia = 0.0
        body.position = tuple(b.position)
        body.velocity = tuple(b.velocity)
        body.angle = b.angle
        body.angular_velocity = b.angular_velocity
        if isinstance(g, Circle):
            shape = pm.Circle(body, g.radius)
        elif isinstance(g, Polygon):
            shape = pm.Poly(body, [tuple(x) for x in g.vertices])
        else:
            shape = pm.Segment(body, tuple(g.a), tuple(g.b), g.radius)
        shape.elasticity = b.material.restitution
        shape.friction = b.material.friction
        space.add(body, shape)
        bodies[b.id] = body
        shapes[shape] = b.id
        inertias.append(inertia)
    m = config.mass
    inertia = np.asarray(inertias)
    ordered = list(bodies.values())
    joints = []
    for j in sorted(project.constraints, key=lambda x: x.id):
        a, b = bodies[j.body], bodies[j.other] if j.other else space.static_body
        if a.body_type != pm.Body.DYNAMIC and b.body_type != pm.Body.DYNAMIC:
            raise SimulationError("INVALID_SCHEMA", "joint requires a dynamic endpoint")
        aa, bb = tuple(j.anchor), tuple(j.other_anchor)
        length = (a.local_to_world(aa) - b.local_to_world(bb)).length
        if j.type == "pin":
            joint = pm.PinJoint(a, b, aa, bb)
            joint.distance = j.distance
            residual = abs(length - j.distance)
        elif j.type == "slide":
            joint = pm.SlideJoint(a, b, aa, bb, j.minimum, j.maximum)
            residual = max(j.minimum - length, length - j.maximum, 0.0)
        else:
            joint = pm.PivotJoint(a, b, aa, bb)
            residual = length
        if residual > max(s.collision_slop, 1e-6):
            raise SimulationError(
                "INVALID_SCHEMA", f"inconsistent initial joint {j.id}: {residual}"
            )
        joint.collide_bodies = False
        space.add(joint)
        joints.append((j, a, b, joint))
    for shape in shapes:
        for hit in space.shape_query(shape):
            if hit.shape == shape:
                continue
            if (
                shape.body.body_type != pm.Body.DYNAMIC
                and hit.shape.body.body_type != pm.Body.DYNAMIC
            ):
                continue
            if any(
                pt.distance < -max(s.collision_slop, 1e-9) for pt in hit.contact_point_set.points
            ):
                raise SimulationError("INVALID_SCHEMA", "initial contact penetration exceeds slop")

    events = []
    step = 0
    penetration = 0.0
    event_overflow = False

    def post(arbiter, space_, data):
        nonlocal penetration, event_overflow
        if len(events) >= MAX_EVENTS:
            event_overflow = True
            return
        a, b = arbiter.shapes
        points = arbiter.contact_point_set
        depth = max((max(0.0, -x.distance) for x in points.points), default=0.0)
        penetration = max(penetration, depth)
        normal = np.asarray(tuple(arbiter.normal))
        impulse = np.asarray(tuple(arbiter.total_impulse))
        tangent = np.array([-normal[1], normal[0]])
        events.append(
            canonical(
                {
                    "event_id": len(events),
                    "step": step,
                    "time_s": step * s.dt,
                    "kind": "contact_impulse",
                    "body_ids": [shapes[a], shapes[b]],
                    "payload": {
                        "first_contact": bool(arbiter.is_first_contact),
                        "normal_a_to_b": normal.tolist(),
                        "impulse_on_a": impulse.tolist(),
                        "normal_impulse_magnitude": abs(float(impulse @ normal)),
                        "tangent_impulse_on_a": float(impulse @ tangent),
                        "effective_restitution": float(arbiter.restitution),
                        "effective_friction": float(arbiter.friction),
                        "penetration_m": depth,
                        "points": [
                            {"a": list(x.point_a), "b": list(x.point_b)} for x in points.points
                        ],
                    },
                }
            )
        )

    space.on_collision(None, None, post_solve=post)

    def state():
        return (
            np.asarray([tuple(b.position) for b in ordered]),
            np.asarray([tuple(b.velocity) for b in ordered]),
            np.asarray([b.angle for b in ordered]),
            np.asarray([b.angular_velocity for b in ordered]),
        )

    forces = sorted(project.forces, key=lambda x: x.id)

    def force_power():
        power = 0.0
        for f in forces:
            body = bodies[f.body]
            if body.body_type != pm.Body.DYNAMIC:
                raise SimulationError("INVALID_SCHEMA", "force requires dynamic body")
            point = body.local_to_world(tuple(f.point or [0.0, 0.0]))
            power += float(np.dot(f.vector, tuple(body.velocity_at_world_point(point))))
        return power

    def apply_forces():
        for f in forces:
            b = bodies[f.body]
            b.apply_force_at_world_point(
                tuple(f.vector), b.local_to_world(tuple(f.point or [0.0, 0.0]))
            )

    def guard(q, v, a, w):
        speed = np.linalg.norm(v, axis=1) + np.abs(w) * np.asarray(radii)
        acc = np.zeros(len(m))
        acc[m > 0] = math.hypot(*project.world.gravity)
        for f in forces:
            i = config.index[f.body]
            if m[i] <= 0:
                raise SimulationError("INVALID_SCHEMA", "force on non-dynamic body")
            mag = math.hypot(*f.vector)
            acc[i] += (
                mag / m[i] + mag * math.hypot(*(f.point or [0.0, 0.0])) * radii[i] / inertia[i]
            )
        sweep = 2 * float(np.max(speed * s.dt + acc * s.dt**2))
        if sweep > 0.25 * min(features):
            raise SimulationError(
                "RESOURCE_LIMIT", "discrete contact sweep guard: reduce dt or speed (not CCD)"
            )

    times = []
    Q = []
    V = []
    A = []
    W = []
    E = []
    P = []
    work = []
    losses = []
    depths = []
    errors = []
    cumulative_work = 0.0

    def save(t, st):
        q, v, a, w = st
        if not all(np.isfinite(x).all() for x in st):
            raise SimulationError("NUMERIC_FAILURE", "nonfinite rigid state")
        energy = float(
            0.5 * np.sum(m[:, None] * v * v)
            + 0.5 * np.sum(inertia * w * w)
            - np.sum(m[:, None] * q * np.asarray(project.world.gravity))
        )
        momentum = np.sum(m[:, None] * v, axis=0)
        vals = []
        for j, b, c, _ in joints:
            d = (b.local_to_world(tuple(j.anchor)) - c.local_to_world(tuple(j.other_anchor))).length
            vals.append(
                abs(d - j.distance)
                if j.type == "pin"
                else max(j.minimum - d, d - j.maximum, 0.0)
                if j.type == "slide"
                else d
            )
        if not (
            np.isfinite([energy, cumulative_work, penetration]).all()
            and np.isfinite(momentum).all()
            and np.isfinite(vals).all()
        ):
            raise SimulationError("NUMERIC_FAILURE", "nonfinite rigid diagnostics")
        times.append(t)
        Q.append(q)
        V.append(v)
        A.append(a)
        W.append(w)
        E.append(energy)
        P.append(momentum)
        work.append(cumulative_work)
        losses.append(0.0)  # masked unavailable in rigid metadata
        depths.append(penetration)
        errors.append(vals)
        if sample_sink is not None:
            sample_sink(
                {
                    "time": t,
                    "position": q,
                    "velocity": v,
                    "energy": E[-1],
                    "momentum": P[-1],
                    "external_work": cumulative_work,
                    "dissipation": 0.0,
                    "angle": a,
                    "omega": w,
                    "penetration": penetration,
                    "constraint_error": vals,
                },
                events,
            )

    st = state()
    guard(*st)
    save(0.0, st)
    status, reason = "COMPLETED", None
    last_tick = 0
    try:
        for step in range(1, s.steps + 1):
            if cancel_token and (
                cancel_token.cancelled
                or (isinstance(cancel_token, RunControl) and not cancel_token.before_tick())
            ):
                status, reason = "CANCELLED", "user cancellation"
                break
            guard(*st)
            power = force_power()
            apply_forces()
            space.step(s.dt)
            new = state()
            if not all(np.isfinite(x).all() for x in new):
                raise SimulationError("NUMERIC_FAILURE", "nonfinite rigid state")
            cumulative_work += s.dt * (power + force_power()) / 2
            st = new
            last_tick = step
            if event_overflow:
                raise SimulationError("RESOURCE_LIMIT", "contact event budget reached")
            if isinstance(cancel_token, RunControl):
                cancel_token.after_tick(step)
            sampled = step % s.sample_stride == 0 or step == s.steps
            if sampled:
                save(step * s.dt, st)
                penetration = 0.0
            if on_progress and (sampled or isinstance(cancel_token, RunControl)):
                on_progress(step, immutable(np.stack(st[:2])))
    except (SimulationError, FloatingPointError) as e:
        status, reason = "FAILED", f"{getattr(e, 'code', 'NUMERIC_FAILURE')}: {e}"
    if times[-1] != last_tick * s.dt:
        try:
            save(last_tick * s.dt, st)
        except (SimulationError, FloatingPointError) as e:
            status, reason = "FAILED", f"{getattr(e, 'code', 'NUMERIC_FAILURE')}: {e}"
    if status == "FAILED":
        while events and json.loads(events[-1])["time_s"] > times[-1]:
            events.pop()
    return RunRecord(
        config,
        status,
        immutable(times),
        immutable(Q),
        immutable(V),
        immutable(E),
        immutable(P),
        immutable(work),
        immutable(losses),
        reason,
        tuple(events),
        immutable(A),
        immutable(W),
        immutable(depths),
        immutable(errors),
    )
