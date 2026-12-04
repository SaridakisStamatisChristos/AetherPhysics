"""Analysis of sealed samples; no numerical interpolation beyond record bounds."""

from itertools import pairwise

import numpy as np

from .contracts import Project, SimulationError


def period(time, signal):
    time = np.asarray(time)
    signal = np.asarray(signal)
    if len(time) < 8 or not np.isfinite(signal).all() or np.ptp(signal) == 0:
        return None
    level = (np.max(signal) + np.min(signal)) / 2
    i = np.flatnonzero((signal[:-1] < level) & (signal[1:] >= level))
    if len(i) < 3:
        return None
    roots = time[i] + (time[i + 1] - time[i]) * (level - signal[i]) / (signal[i + 1] - signal[i])
    value = float(np.median(np.diff(roots)))
    if np.max(np.diff(time)) > value / 10:
        return None
    return value


def compare_runs(a, b):
    if a.config.body_ids != b.config.body_ids:
        raise SimulationError("INVALID_SCHEMA", "incompatible body IDs")
    pa = Project.model_validate_json(a.config.project_bytes)
    pb = Project.model_validate_json(b.config.project_bytes)
    if pa.backend != pb.backend:
        raise SimulationError("INVALID_SCHEMA", "incompatible backends")
    if pa.units != pb.units:
        raise SimulationError("INVALID_SCHEMA", "incompatible units")
    lo = max(a.time[0], b.time[0])
    hi = min(a.time[-1], b.time[-1])
    if hi <= lo:
        raise SimulationError("INVALID_SCHEMA", "no overlapping time interval")
    t = np.unique(
        np.concatenate(
            (
                [lo, hi],
                a.time[(a.time >= lo) & (a.time <= hi)],
                b.time[(b.time >= lo) & (b.time <= hi)],
            )
        )
    )

    def interp(r):
        if r.angle is not None:
            indices = np.searchsorted(r.time, t, side="right") - 1
            return r.position[indices].reshape(len(t), -1)
        return np.stack(
            [np.interp(t, r.time, x) for x in r.position.reshape(len(r.time), -1).T], axis=1
        )

    error = interp(a) - interp(b)
    return {
        "start_s": float(lo),
        "end_s": float(hi),
        "samples": len(t),
        "position_rms": float(np.sqrt(np.mean(error**2))),
        "alignment": "causal saved state"
        if a.angle is not None
        else "linear position interpolation",
        "position_max_abs": float(np.max(np.abs(error))),
        "units": "m" if pa.units == "SI" else "1",
    }


def observable(run, body_id, quantity):
    """Return original samples and units; point force is recomputed at sample time."""
    from .contracts import Project
    from .mechanics import evaluate

    project = Project.model_validate_json(run.config.project_bytes)
    if body_id not in run.config.index:
        raise SimulationError("INVALID_SCHEMA", "unknown body")
    i = run.config.index[body_id]
    scalar = {"angle": (run.angle, "rad"), "omega": (run.omega, "rad/s")}
    if quantity in scalar:
        values, unit = scalar[quantity]
        if values is None:
            raise SimulationError("UNSUPPORTED_MODEL", "angular quantity unavailable")
        return values[:, i], unit if project.units == "SI" else "1"
    if quantity not in (
        "position.x",
        "position.y",
        "velocity.x",
        "velocity.y",
        "force.x",
        "force.y",
        "acceleration.x",
        "acceleration.y",
    ):
        raise SimulationError("UNSUPPORTED_MODEL", "unknown observable")
    name, axis = quantity.split(".")
    axis = 0 if axis == "x" else 1
    units = {"position": "m", "velocity": "m/s", "force": "N", "acceleration": "m/s²"}
    if name in ("position", "velocity"):
        data = getattr(run, name)[:, i, axis]
    else:
        if project.backend != "point":
            raise SimulationError("UNSUPPORTED_MODEL", "continuous contact force unavailable")
        data = np.asarray(
            [
                evaluate(project, run.config.index, run.config.mass, q, v, t)[0][i, axis]
                for t, q, v in zip(run.time, run.position, run.velocity)
            ]
        )
        if name == "acceleration":
            data = data / run.config.mass[i]
    return data, units[name] if project.units == "SI" else "1"


def summarize_observable(run, body_id, quantity):
    x, unit = observable(run, body_id, quantity)
    duration = run.time[-1] - run.time[0]
    integral = float(np.sum(np.diff(run.time) * (x[1:] ** 2 + x[:-1] ** 2) / 2))
    return {
        "quantity": quantity,
        "body_id": body_id,
        "unit": unit,
        "samples": len(x),
        "minimum": float(x.min()),
        "maximum": float(x.max()),
        "rms": float(np.sqrt(integral / duration)) if duration > 0 else None,
        "period": period(run.time, x),
        "algorithm": "sample extrema; time-weighted trapezoid RMS",
    }


def invariants(run):
    m = run.config.mass
    if np.sum(m) <= 0:
        raise SimulationError("UNSUPPORTED_MODEL", "no massive dynamic body")
    q, v = run.position, run.velocity
    com = np.sum(q * m[None, :, None], axis=1) / np.sum(m)
    angular = np.sum(m[None, :] * (q[:, :, 0] * v[:, :, 1] - q[:, :, 1] * v[:, :, 0]), axis=1)
    if run.angle is not None:
        project = Project.model_validate_json(run.config.project_bytes)
        from .contracts import Circle

        try:
            import pymunk
        except ImportError as e:
            raise SimulationError("DEPENDENCY_UNAVAILABLE", "pymunk required for inertia") from e
        inertia = []
        for b in sorted(project.bodies, key=lambda x: x.id):
            if b.kind != "dynamic":
                inertia.append(0.0)
            elif b.inertia is not None:
                inertia.append(b.inertia)
            elif isinstance(b.geometry, Circle):
                inertia.append(0.5 * b.mass * b.geometry.radius**2)
            else:
                inertia.append(
                    pymunk.moment_for_poly(b.mass, [tuple(v) for v in b.geometry.vertices])
                )
        angular += np.sum(run.omega * np.asarray(inertia)[None, :], axis=1)
    return com, angular


def orbital_elements(run, sample=-1):
    """Unsoftened isolated two-body system only; relative orbit."""
    from .contracts import Gravity

    p = Project.model_validate_json(run.config.project_bytes)
    if (
        len(p.bodies) != 2
        or p.backend != "point"
        or any(p.world.gravity)
        or len(p.forces) != 1
        or not isinstance(p.forces[0], Gravity)
        or p.forces[0].softening
    ):
        raise SimulationError(
            "UNSUPPORTED_MODEL", "Kepler elements require isolated unsoftened binary"
        )
    mu = p.forces[0].G * float(np.sum(run.config.mass))
    q = run.position[sample, 1] - run.position[sample, 0]
    v = run.velocity[sample, 1] - run.velocity[sample, 0]
    radius = float(np.linalg.norm(q))
    if radius == 0:
        raise SimulationError("SINGULARITY", "coincident binary")
    h = float(q[0] * v[1] - q[1] * v[0])
    specific = float(v @ v / 2 - mu / radius)
    evec = np.array([v[1] * h, -v[0] * h]) / mu - q / radius
    a = -mu / (2 * specific) if specific < 0 else None
    return {
        "mu": mu,
        "separation": radius,
        "specific_energy": specific,
        "eccentricity": float(np.linalg.norm(evec)),
        "semimajor_axis": a,
        "period": float(2 * np.pi * np.sqrt(a**3 / mu)) if a is not None else None,
        "unit_system": p.units,
    }


def convergence(scene, steps=None):
    """Three fixed-step runs, same horizon; differences are self-convergence, not truth."""
    import math

    from .contracts import Project
    from .sdk import simulate

    p = Project.model_validate(scene.model_dump())
    if p.backend != "point" or p.solver.method not in ("euler", "semi_implicit", "verlet", "rk4"):
        raise SimulationError("UNSUPPORTED_MODEL", "fixed smooth point solver required")
    base = p.solver.steps if steps is None else steps
    runs = []
    for factor in (1, 2, 4):
        x = p.model_dump()
        x["solver"].update(
            dt=p.solver.dt / factor,
            steps=base * factor,
            sample_stride=max(1, base * factor // 1000),
        )
        result = simulate(Project.model_validate(x))
        if result.status != "COMPLETED":
            raise SimulationError("NUMERIC_FAILURE", "refinement run failed")
        runs.append(result)
    errors = [float(np.linalg.norm(a.position[-1] - b.position[-1])) for a, b in pairwise(runs)]
    floor = 100 * np.finfo(float).eps * max(1.0, float(np.linalg.norm(runs[-1].position[-1])))
    return {
        "position_differences": errors,
        "observed_self_convergence_order": math.log2(errors[0] / errors[1])
        if min(errors) > floor
        else None,
        "warning": "self-convergence, not an independent accuracy oracle",
    }
