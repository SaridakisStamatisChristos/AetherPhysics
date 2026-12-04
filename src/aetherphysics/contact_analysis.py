"""Discrete contact measurements. Impulses are not continuous forces."""

import numpy as np

from .contracts import Project, SimulationError, strict_loads


def impulse_history(run, body_id=None):
    if run.angle is None:
        raise SimulationError("UNSUPPORTED_MODEL", "contact impulses require rigid2d")
    if body_id is not None and body_id not in run.config.body_ids:
        raise SimulationError("INVALID_SCHEMA", "unknown body")
    records = []
    for raw in run.events:
        event = strict_loads(raw)
        if event["kind"] != "contact_impulse":
            continue
        if body_id is not None and body_id not in event["body_ids"]:
            continue
        data = event["payload"]
        records.append(
            {
                "time": event["time_s"],
                "body_ids": event["body_ids"],
                "normal": data["normal_impulse_magnitude"],
                "tangent": data["tangent_impulse_on_a"],
                "first_contact": data["first_contact"],
            }
        )
    return records


def equilibrium(run, window=1.0):
    """Report observed late-time motion; not a claim of static force balance."""
    if run.angle is None:
        raise SimulationError("UNSUPPORTED_MODEL", "rigid2d record required")
    if not np.isfinite(window) or window <= 0:
        raise SimulationError("INVALID_SCHEMA", "positive finite window required")
    mask = run.time >= max(run.time[0], run.time[-1] - window)
    moving = run.config.mass > 0
    if not np.any(moving):
        raise SimulationError("UNSUPPORTED_MODEL", "no dynamic bodies")
    return {
        "support": "estimated",
        "start": float(run.time[mask][0]),
        "end": float(run.time[-1]),
        "maximum_speed": float(np.linalg.norm(run.velocity[mask][:, moving], axis=-1).max()),
        "maximum_angular_speed": float(np.abs(run.omega[mask][:, moving]).max()),
        "maximum_penetration": float(run.penetration[mask].max()),
        "warning": "sampled motion diagnostic, not static force/reaction calibration",
    }


def contact_refinement(scene):
    """Same horizon, half timestep, measured differences rather than exact-impact claims."""
    from .analysis import compare_runs
    from .sdk import simulate

    if scene.backend != "rigid2d":
        raise SimulationError("UNSUPPORTED_MODEL", "rigid2d project required")
    data = scene.model_dump()
    data["solver"]["dt"] /= 2
    data["solver"]["steps"] *= 2
    data["solver"]["sample_stride"] *= 2
    a = simulate(scene)
    b = simulate(Project.model_validate(data))
    if a.status != "COMPLETED" or b.status != "COMPLETED":
        raise SimulationError("NUMERIC_FAILURE", "contact refinement failed")
    return {
        "coarse_dt": scene.solver.dt,
        "fine_dt": scene.solver.dt / 2,
        "comparison": compare_runs(a, b),
        "coarse": equilibrium(a),
        "fine": equilibrium(b),
    }
