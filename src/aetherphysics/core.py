"""Deterministic point compiler and bounded simulation loop."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from threading import Condition, Event
from types import MappingProxyType
from uuid import uuid4

import numpy as np

from .contracts import Project, SimulationError, canonical
from .mechanics import compile_evaluator, fixed_step


def immutable(a):
    a = np.ascontiguousarray(a, dtype="<f8")
    return np.frombuffer(a.tobytes(), dtype="<f8").reshape(a.shape)


@dataclass(frozen=True)
class RunConfig:
    project_bytes: bytes
    body_ids: tuple[str, ...]
    index: object
    mass: np.ndarray
    initial: np.ndarray
    max_samples: int


def compile_project(scene):
    try:
        project = Project.model_validate(
            scene.model_dump() if isinstance(scene, Project) else scene
        )
    except ValueError as e:
        raise SimulationError("INVALID_SCHEMA", str(e)) from e
    count = (project.solver.steps - 1) // project.solver.sample_stride + 2
    limit = project.solver.saved_sample_limit or 10_000
    if (
        count > limit
        or count * 8 * (len(project.bodies) * 12 + len(project.constraints) + 10) > 2 * 1024**3
    ):
        raise SimulationError(
            "RESOURCE_LIMIT", f"increase sample stride; max {limit} samples / 2 GiB"
        )
    if project.world.floor is not None and project.solver.method not in ("RK45", "DOP853"):
        raise SimulationError("UNSUPPORTED_MODEL", "floor crossing requires RK45 or DOP853")
    bodies = sorted(project.bodies, key=lambda x: x.id)
    ids = tuple(x.id for x in bodies)
    return RunConfig(
        canonical(project),
        ids,
        MappingProxyType({x: i for i, x in enumerate(ids)}),
        immutable([b.mass if b.mass is not None else 0.0 for b in bodies]),
        immutable([[b.position for b in bodies], [b.velocity for b in bodies]]),
        count,
    )


class CancelToken:
    def __init__(self):
        self._event = Event()

    def cancel(self):
        self._event.set()

    @property
    def cancelled(self):
        return self._event.is_set()


class RunControl(CancelToken):
    """Fixed-step cooperative pause and one-tick permits."""

    def __init__(self):
        super().__init__()
        self._cv = Condition()
        self._paused = False
        self._permits = 0
        self._tick = 0

    @property
    def tick(self):
        with self._cv:
            return self._tick

    @property
    def paused(self):
        with self._cv:
            return self._paused

    def pause(self):
        with self._cv:
            self._paused = True
            self._permits = 0

    def resume(self):
        with self._cv:
            self._paused = False
            self._permits = 0
            self._cv.notify_all()

    def single_step(self):
        with self._cv:
            if not self._paused:
                raise RuntimeError("single step requires paused fixed run")
            self._permits += 1
            self._cv.notify_all()

    def cancel(self):
        super().cancel()
        with self._cv:
            self._cv.notify_all()

    def before_tick(self):
        with self._cv:
            while self._paused and not self._permits and not self.cancelled:
                self._cv.wait()
            if self.cancelled:
                return False
            if self._paused:
                self._permits -= 1
            return True

    def after_tick(self, i):
        with self._cv:
            self._tick = i


@dataclass(frozen=True)
class RunRecord:
    config: RunConfig
    status: str
    time: np.ndarray
    position: np.ndarray
    velocity: np.ndarray
    energy: np.ndarray
    momentum: np.ndarray
    external_work: np.ndarray
    dissipation: np.ndarray
    reason: str | None = None
    events: tuple[bytes, ...] = ()
    angle: np.ndarray | None = None
    omega: np.ndarray | None = None
    penetration: np.ndarray | None = None
    constraint_error: np.ndarray | None = None
    run_id: str = field(default_factory=lambda: uuid4().hex)
    solver_diagnostics: Mapping[str, float | int] = field(default_factory=dict)
    provenance: bytes | None = None

    def __post_init__(self):
        object.__setattr__(
            self, "solver_diagnostics", MappingProxyType(dict(self.solver_diagnostics))
        )


def run_point(config, on_progress=None, cancel_token=None, sample_sink=None):
    project = Project.model_validate_json(config.project_bytes)
    m = config.mass
    settings = project.solver
    y = config.initial.copy()
    h = settings.dt
    times, positions, velocities, energies, momenta, work, loss = [], [], [], [], [], [], []
    cumulative_work = cumulative_loss = 0.0
    t = 0.0
    status, reason = "COMPLETED", None

    force_model = compile_evaluator(project, config.index, m)

    def diagnostic(t, y):
        return force_model(y[0], y[1], t)

    def rhs(t, y):
        f, _, _, _ = diagnostic(t, y)
        return np.stack((y[1], f / m[:, None]))

    def save(t, y, diag):
        _, u, _, _ = diag
        energy = float(0.5 * np.sum(m[:, None] * y[1] ** 2) + u)
        momentum = np.sum(m[:, None] * y[1], axis=0)
        if (
            not np.isfinite(y).all()
            or not np.isfinite(energy)
            or not np.isfinite(momentum).all()
            or not np.isfinite([cumulative_work, cumulative_loss]).all()
        ):
            raise SimulationError("NUMERIC_FAILURE", "nonfinite diagnostics")
        times.append(t)
        positions.append(y[0].copy())
        velocities.append(y[1].copy())
        energies.append(energy)
        momenta.append(momentum)
        work.append(cumulative_work)
        loss.append(cumulative_loss)
        if sample_sink is not None:
            sample_sink(
                {
                    "time": t,
                    "position": y[0],
                    "velocity": y[1],
                    "energy": energy,
                    "momentum": momentum,
                    "external_work": cumulative_work,
                    "dissipation": cumulative_loss,
                }
            )

    with np.errstate(over="raise", invalid="raise", divide="raise"):
        try:
            prev = diagnostic(t, y)
            save(t, y, prev)
            for i in range(1, settings.steps + 1):
                if cancel_token and (
                    cancel_token.cancelled
                    or (isinstance(cancel_token, RunControl) and not cancel_token.before_tick())
                ):
                    status, reason = "CANCELLED", "user cancellation"
                    break
                new = fixed_step(settings.method, rhs, t, y, h)
                new_t = i * h
                if not np.isfinite(new).all():
                    raise SimulationError("NUMERIC_FAILURE", "nonfinite state")
                diag = diagnostic(new_t, new)
                cumulative_work += h * (prev[2] + diag[2]) / 2
                cumulative_loss += h * (prev[3] + diag[3]) / 2
                y, t, prev = new, new_t, diag
                if isinstance(cancel_token, RunControl):
                    cancel_token.after_tick(i)
                sampled = i % settings.sample_stride == 0 or i == settings.steps
                if sampled:
                    save(t, y, prev)
                if on_progress and (sampled or isinstance(cancel_token, RunControl)):
                    on_progress(i, immutable(y))
            if times[-1] != t:
                save(t, y, prev)
        except (FloatingPointError, SimulationError) as e:
            if not times:
                raise SimulationError(getattr(e, "code", "NUMERIC_FAILURE"), str(e)) from e
            status, reason = "FAILED", f"{getattr(e, 'code', 'NUMERIC_FAILURE')}: {e}"
    if not times:
        raise SimulationError("NUMERIC_FAILURE", reason or "initial state invalid")
    return RunRecord(
        config,
        status,
        immutable(times),
        immutable(positions),
        immutable(velocities),
        immutable(energies),
        immutable(momenta),
        immutable(work),
        immutable(loss),
        reason,
    )
