"""Segmented SciPy integration, dense samples and explicit floor termination."""

from __future__ import annotations

import numpy as np
from scipy.integrate import solve_ivp

from .contracts import Project, SimulationError, canonical
from .core import RunRecord, immutable
from .mechanics import evaluate


def run_adaptive(config, on_progress=None, cancel_token=None, sample_sink=None):
    project = Project.model_validate_json(config.project_bytes)
    s = project.solver
    n = len(config.body_ids)
    m = config.mass
    y = np.concatenate((config.initial.reshape(-1), [0.0, 0.0]))
    times, samples = [], []
    energies = []
    nfev = 0
    accepted_steps = 0
    segments = 0
    component_atol = np.concatenate(
        (
            np.full(2 * n, s.position_atol or s.atol),
            np.full(2 * n, s.velocity_atol or s.atol),
            np.full(2, s.work_atol or s.atol),
        )
    )
    events = []
    floor = project.world.floor
    t = 0.0
    status, reason = "COMPLETED", None

    def diag(t, z):
        q, v = z[:-2].reshape(2, n, 2)
        return evaluate(project, config.index, m, q, v, t)

    def rhs(t, z):
        f, _, power, loss = diag(t, z)
        _, v = z[:-2].reshape(2, n, 2)
        return np.concatenate((v.ravel(), (f / m[:, None]).ravel(), [power, loss]))

    def save(t, z):
        if not np.isfinite(z).all():
            raise SimulationError("NUMERIC_FAILURE", "nonfinite adaptive state")
        if times and t == times[-1]:
            return
        q, v = z[:-2].reshape(2, n, 2)
        _, u, _, _ = diag(t, z)
        energy = float(0.5 * np.sum(m[:, None] * v**2) + u)
        momentum = np.sum(m[:, None] * v, axis=0)
        if not np.isfinite(energy) or not np.isfinite(momentum).all():
            raise SimulationError("NUMERIC_FAILURE", "nonfinite adaptive energy")
        if sample_sink is not None:
            sample_sink(
                {
                    "time": t,
                    "position": q,
                    "velocity": v,
                    "energy": energy,
                    "momentum": momentum,
                    "external_work": z[-2],
                    "dissipation": z[-1],
                },
                events,
            )
        energies.append(energy)
        times.append(float(t))
        samples.append(z.copy())

    def crossing(i):
        def event(t, z):
            return z[:-2].reshape(2, n, 2)[0, i, 1] - floor

        event.terminal = True
        event.direction = -1
        return event

    def event_record(t, z, i):
        events.append(
            canonical(
                {
                    "event_id": len(events),
                    "step": int(t / s.dt),
                    "time_s": float(t),
                    "kind": "floor_crossing",
                    "body_ids": [config.body_ids[i]],
                    "payload": {"position": z[:-2].reshape(2, n, 2)[0, i].tolist()},
                }
            )
        )

    try:
        save(0.0, y)
        # A floor at initial time is terminal if already below, descending,
        # or stationary vertically with downward acceleration. Upward launch is valid.
        hit = None
        if floor is not None:
            q, v = config.initial
            a = rhs(0.0, y)[2 * n : 4 * n].reshape(n, 2)
            for i in range(n):
                if q[i, 1] < floor or (
                    q[i, 1] == floor and (v[i, 1] < 0 or (v[i, 1] == 0 and a[i, 1] <= 0))
                ):
                    hit = i
                    break
        if hit is not None:
            event_record(0.0, y, hit)
            reason = "floor_crossing"
        else:
            next_sample = s.sample_stride
            for first in range(0, s.steps, 128):
                if cancel_token and cancel_token.cancelled:
                    status, reason = "CANCELLED", "user cancellation"
                    break
                stop = min(first + 128, s.steps) * s.dt
                result = solve_ivp(
                    rhs,
                    (t, stop),
                    y,
                    method=s.method,
                    rtol=s.rtol,
                    atol=component_atol,
                    max_step=s.dt,
                    dense_output=True,
                    events=None if floor is None else [crossing(i) for i in range(n)],
                )
                nfev += result.nfev
                accepted_steps += len(result.t) - 1
                segments += 1
                if not result.success or result.sol is None:
                    raise SimulationError("NUMERIC_FAILURE", result.message)
                actual = float(result.t[-1])
                while next_sample <= s.steps and next_sample * s.dt <= actual:
                    sample_t = next_sample * s.dt
                    save(sample_t, result.sol(sample_t))
                    next_sample += s.sample_stride
                y = result.y[:, -1].copy()
                t = actual
                if result.status == 1:
                    for i, roots in enumerate(result.t_events):
                        if len(roots):
                            event_record(t, y, i)
                    save(t, y)
                    reason = "floor_crossing"
                    break
                if on_progress:
                    on_progress(min(first + 128, s.steps), immutable(y[:-2].reshape(2, n, 2)))
            save(t, y)
    except (ValueError, FloatingPointError, SimulationError) as e:
        status, reason = "FAILED", f"{getattr(e, 'code', 'NUMERIC_FAILURE')}: {e}"
    if not times:
        raise SimulationError("NUMERIC_FAILURE", reason or "invalid initial state")
    z = np.asarray(samples)
    q = z[:, : 2 * n].reshape(-1, n, 2)
    v = z[:, 2 * n : 4 * n].reshape(-1, n, 2)
    return RunRecord(
        config,
        status,
        immutable(times),
        immutable(q),
        immutable(v),
        immutable(energies),
        immutable(np.sum(m[None, :, None] * v, axis=1)),
        immutable(z[:, -2]),
        immutable(z[:, -1]),
        reason,
        tuple(events),
        solver_diagnostics={
            "segments": segments,
            "rhs_evaluations": nfev,
            "accepted_steps": accepted_steps,
            "max_step": s.dt,
            "atol_position": s.position_atol or s.atol,
            "atol_velocity": s.velocity_atol or s.atol,
            "atol_work": s.work_atol or s.atol,
        },
    )
