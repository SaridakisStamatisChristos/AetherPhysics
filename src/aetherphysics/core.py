"""Deterministic point compiler and bounded simulation loop."""
from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from threading import Event

import numpy as np

from .contracts import Project, SimulationError, canonical
from .mechanics import evaluate, fixed_step


def immutable(a):
    a = np.ascontiguousarray(a,dtype="<f8")
    return np.frombuffer(a.tobytes(),dtype="<f8").reshape(a.shape)


@dataclass(frozen=True)
class RunConfig:
    project_bytes: bytes
    body_ids: tuple[str,...]
    index: object
    mass: np.ndarray
    initial: np.ndarray
    max_samples: int


def compile_project(scene):
    try:
        project = Project.model_validate(scene.model_dump() if isinstance(scene,Project) else scene)
    except ValueError as e:
        raise SimulationError("INVALID_SCHEMA",str(e)) from e
    count = (project.solver.steps-1)//project.solver.sample_stride+2
    if count > 10000 or count*8*(len(project.bodies)*12+len(project.constraints)+10) > 2*1024**3:
        raise SimulationError("RESOURCE_LIMIT","increase sample stride; max 10000 samples / 2 GiB")
    if project.world.floor is not None and project.solver.method not in ("RK45","DOP853"):
        raise SimulationError("UNSUPPORTED_MODEL","floor crossing requires RK45 or DOP853")
    bodies = sorted(project.bodies,key=lambda x:x.id)
    ids = tuple(x.id for x in bodies)
    return RunConfig(canonical(project),ids,MappingProxyType({x:i for i,x in enumerate(ids)}),
                     immutable([b.mass if b.mass is not None else 0. for b in bodies]),
                     immutable([[b.position for b in bodies],[b.velocity for b in bodies]]),count)


class CancelToken:
    def __init__(self):
        self._event = Event()

    def cancel(self):
        self._event.set()

    @property
    def cancelled(self):
        return self._event.is_set()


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


def run_point(config, on_progress=None, cancel_token=None):
    project = Project.model_validate_json(config.project_bytes)
    m = config.mass
    settings = project.solver
    y = config.initial.copy()
    h = settings.dt
    times, positions, velocities, energies, momenta, work, loss = [],[],[],[],[],[],[]
    cumulative_work = cumulative_loss = 0.
    t = 0.
    status, reason = "COMPLETED", None

    def diagnostic(t,y):
        return evaluate(project,config.index,m,y[0],y[1],t)

    def rhs(t,y):
        f, _, _, _ = diagnostic(t,y)
        return np.stack((y[1],f/m[:,None]))

    def save(t,y,diag):
        _, u, _, _ = diag
        times.append(t)
        positions.append(y[0].copy())
        velocities.append(y[1].copy())
        energies.append(float(0.5*np.sum(m[:,None]*y[1]**2)+u))
        momenta.append(np.sum(m[:,None]*y[1],axis=0))
        work.append(cumulative_work)
        loss.append(cumulative_loss)

    with np.errstate(over="raise",invalid="raise",divide="raise"):
        try:
            prev = diagnostic(t,y)
            save(t,y,prev)
            for i in range(1,settings.steps+1):
                if cancel_token and cancel_token.cancelled:
                    status, reason = "CANCELLED","user cancellation"
                    break
                new = fixed_step(settings.method,rhs,t,y,h)
                new_t = i*h
                if not np.isfinite(new).all():
                    raise SimulationError("NUMERIC_FAILURE","nonfinite state")
                diag = diagnostic(new_t,new)
                cumulative_work += h*(prev[2]+diag[2])/2
                cumulative_loss += h*(prev[3]+diag[3])/2
                y,t,prev = new,new_t,diag
                if i % settings.sample_stride == 0 or i == settings.steps:
                    save(t,y,prev)
                    if on_progress:
                        on_progress(i,immutable(y))
            if times[-1] != t:
                save(t,y,prev)
        except (FloatingPointError,SimulationError) as e:
            status, reason = "FAILED",f"{getattr(e,'code','NUMERIC_FAILURE')}: {e}"
    if not times:
        raise SimulationError("NUMERIC_FAILURE",reason or "initial state invalid")
    return RunRecord(config,status,immutable(times),immutable(positions),immutable(velocities),
                     immutable(energies),immutable(momenta),immutable(work),immutable(loss),reason)
