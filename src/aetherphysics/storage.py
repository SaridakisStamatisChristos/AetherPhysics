"""Atomic small-run persistence; no pickle and no untrusted archive extraction."""

from __future__ import annotations

import hashlib
import math
import os
import platform
import shutil
import tempfile
import zipfile
from importlib.metadata import version
from pathlib import Path

import numpy as np

from .contracts import Project, SimulationError, Solver, canonical, strict_loads
from .core import RunRecord, compile_project, immutable

FIELDS = ("time", "position", "velocity", "energy", "momentum", "external_work", "dissipation")
RIGID_FIELDS = ("angle", "omega", "penetration", "constraint_error")
MAX_BYTES = 2 * 1024**3


def run_fields(run):
    return FIELDS + RIGID_FIELDS if run.angle is not None else FIELDS


def file_hash(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda: f.read(1024**2), b""):
            h.update(chunk)
    return h.hexdigest()


def state_digest(run):
    h = hashlib.sha256(run.config.project_bytes)
    for key in run_fields(run):
        h.update(getattr(run, key).tobytes())
    h.update(canonical({"status": run.status, "reason": run.reason}))
    for event in run.events:
        h.update(event + b"\n")
    return h.hexdigest()


def capture_provenance(rigid=False):
    return canonical(
        {
            "source_revision": os.environ.get("AETHER_CANDIDATE_SHA")
            or os.environ.get("GITHUB_SHA"),
            "environment": {
                "python": platform.python_version(),
                "platform": platform.platform(),
                "machine": platform.machine(),
                "processor": platform.processor(),
                "threads": {
                    k: os.environ.get(k)
                    for k in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS")
                },
                "numpy": version("numpy"),
                "scipy": version("scipy"),
                "pymunk": version("pymunk") if rigid else None,
            },
        }
    )


def validate_record(run):
    """Check semantic invariants independently of declared file hashes."""
    p = Project.model_validate_json(run.config.project_bytes)
    t = run.time
    if run.status not in ("COMPLETED", "FAILED", "CANCELLED"):
        raise ValueError("invalid run status")
    if (
        t.ndim != 1
        or not 1 <= len(t) <= run.config.max_samples
        or not np.isfinite(t).all()
        or t[0] != 0
        or np.any(np.diff(t) <= 0)
    ):
        raise ValueError("invalid sample time")
    end = p.solver.dt * p.solver.steps
    tol = max(1e-12, abs(end) * 1e-12)
    if t[-1] > end + tol:
        raise ValueError("run exceeds configured horizon")
    if run.status == "COMPLETED" and run.reason != "floor_crossing" and abs(t[-1] - end) > tol:
        raise ValueError("completed run does not reach configured horizon")
    if run.status != "COMPLETED" and not isinstance(run.reason, str):
        raise ValueError("partial run requires reason")
    n = len(run.config.body_ids)
    count = len(t)
    for k in run_fields(run):
        a = getattr(run, k)
        shape = (
            (count, n, 2)
            if k in ("position", "velocity")
            else (count, 2)
            if k == "momentum"
            else (count, n)
            if k in ("angle", "omega")
            else (count, len(p.constraints))
            if k == "constraint_error"
            else (count,)
        )
        if a is None or a.shape != shape or a.dtype != np.dtype("<f8") or not np.isfinite(a).all():
            raise ValueError("invalid record array: " + k)
    if not np.array_equal(run.position[0], run.config.initial[0]) or not np.array_equal(
        run.velocity[0], run.config.initial[1]
    ):
        raise ValueError("initial state mismatch")
    if (p.backend == "rigid2d") != (run.angle is not None):
        raise ValueError("record backend mismatch")
    if run.angle is not None:
        specs = sorted(p.bodies, key=lambda x: x.id)
        if not np.array_equal(run.angle[0], [b.angle for b in specs]) or not np.array_equal(
            run.omega[0], [b.angular_velocity for b in specs]
        ):
            raise ValueError("initial angular state mismatch")
    previous = -1.0
    floor_seen = False
    for i, raw in enumerate(run.events):
        event = strict_loads(raw)
        if not isinstance(event, dict) or set(event) != {
            "event_id",
            "step",
            "time_s",
            "kind",
            "body_ids",
            "payload",
        }:
            raise ValueError("invalid event record")
        tick, et, ids = event["step"], event["time_s"], event["body_ids"]
        if (
            type(event["event_id"]) is not int
            or event["event_id"] != i
            or type(tick) is not int
            or not 0 <= tick <= p.solver.steps
            or type(et) not in (int, float)
            or not previous <= et <= t[-1] + tol
            or not 0 <= et
        ):
            raise ValueError("invalid event order/time")
        if (
            not isinstance(ids, list)
            or not ids
            or any(not isinstance(x, str) or x not in run.config.index for x in ids)
            or not isinstance(event["payload"], dict)
        ):
            raise ValueError("invalid event identity/payload")
        if event["kind"] == "floor_crossing":
            if (
                p.backend != "point"
                or p.world.floor is None
                or len(ids) != 1
                or abs(et - t[-1]) > tol
            ):
                raise ValueError("invalid floor event")
            xy = event["payload"].get("position")
            if (
                not isinstance(xy, list)
                or len(xy) != 2
                or not np.array_equal(xy, run.position[-1, run.config.index[ids[0]]])
            ):
                raise ValueError("floor event position mismatch")
            floor_seen = True
        elif event["kind"] == "contact_impulse":
            if (
                p.backend != "rigid2d"
                or len(ids) != 2
                or ids[0] == ids[1]
                or abs(et - tick * p.solver.dt) > tol
            ):
                raise ValueError("invalid contact event")
            payload = event["payload"]
            for key in ("normal_a_to_b", "impulse_on_a"):
                v = payload.get(key)
                if (
                    not isinstance(v, list)
                    or len(v) != 2
                    or any(type(x) not in (int, float) or not math.isfinite(x) for x in v)
                ):
                    raise ValueError("invalid contact vector")
            for key in (
                "normal_impulse_magnitude",
                "tangent_impulse_on_a",
                "effective_restitution",
                "effective_friction",
                "penetration_m",
            ):
                v = payload.get(key)
                if type(v) not in (int, float) or not math.isfinite(v):
                    raise ValueError("invalid contact scalar")
            if type(payload.get("first_contact")) is not bool or not isinstance(
                payload.get("points"), list
            ):
                raise ValueError("invalid contact details")
            for point in payload["points"]:
                if (
                    not isinstance(point, dict)
                    or set(point) != {"a", "b"}
                    or any(
                        not isinstance(v, list)
                        or len(v) != 2
                        or any(type(x) not in (int, float) or not math.isfinite(x) for x in v)
                        for v in point.values()
                    )
                ):
                    raise ValueError("invalid contact point")
        else:
            raise ValueError("unknown event kind")
        previous = et
    if run.reason == "floor_crossing" and not floor_seen:
        raise ValueError("missing terminal floor event")


def seal(run, output_dir):
    try:
        validate_record(run)
    except (ValueError, TypeError, KeyError, AttributeError) as exc:
        raise SimulationError("INVALID_SCHEMA", str(exc)) from exc
    root = Path(output_dir)
    root.mkdir(parents=True, exist_ok=True)
    fields = run_fields(run)
    planned = sum(getattr(run, x).nbytes for x in fields)
    if shutil.disk_usage(root).free < planned + 16 * 1024**2:
        raise SimulationError("RESOURCE_LIMIT", "insufficient disk reserve")
    uid = run.run_id
    if not isinstance(uid, str) or len(uid) != 32 or any(c not in "0123456789abcdef" for c in uid):
        raise SimulationError("INVALID_SCHEMA", "invalid run ID")
    if (root / uid).exists():
        raise SimulationError("IO_ERROR", "run already exists")
    stage = Path(tempfile.mkdtemp(prefix=".staging-", dir=root))
    try:
        (stage / "project.json").write_bytes(run.config.project_bytes)
        np.savez(stage / "trajectory.npz", **{k: getattr(run, k) for k in fields})
        (stage / "events.jsonl").write_bytes(b"".join(x + b"\n" for x in run.events))
        (stage / "diagnostics.json").write_bytes(
            canonical({"reason": run.reason, "solver": dict(run.solver_diagnostics)})
        )
        (stage / "metrics.json").write_bytes(
            canonical(
                {"energy_initial": float(run.energy[0]), "energy_final": float(run.energy[-1])}
            )
        )
        files = {
            f.name: {"sha256": file_hash(f), "size": f.stat().st_size} for f in stage.iterdir()
        }
        manifest = {
            "schema_version": 1,
            "run_id": uid,
            "status": run.status,
            "body_ids": list(run.config.body_ids),
            "state_digest": state_digest(run),
            "scene_hash": hashlib.sha256(run.config.project_bytes).hexdigest(),
            "start_s": float(run.time[0]),
            "end_s": float(run.time[-1]),
            "reason": run.reason,
            "files": files,
            "source_revision": os.environ.get("AETHER_CANDIDATE_SHA")
            or os.environ.get("GITHUB_SHA"),
            "configuration_hash": hashlib.sha256(run.config.project_bytes).hexdigest(),
            "solver": Project.model_validate_json(run.config.project_bytes).solver.model_dump(
                mode="json"
            ),
            "unit_system": Project.model_validate_json(run.config.project_bytes).units,
            "environment": {
                "python": platform.python_version(),
                "platform": platform.platform(),
                "machine": platform.machine(),
                "processor": platform.processor(),
                "threads": {
                    k: os.environ.get(k)
                    for k in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS")
                },
                "numpy": version("numpy"),
                "scipy": version("scipy"),
                "pymunk": version("pymunk") if run.angle is not None else None,
            },
            "unsupported_fields": ["dissipation"] if run.angle is not None else [],
            "arrays": {k: {"shape": list(getattr(run, k).shape), "dtype": "<f8"} for k in fields},
        }
        if run.provenance is not None:
            origin = strict_loads(run.provenance)
            manifest["source_revision"] = origin["source_revision"]
            manifest["environment"] = origin["environment"]
        (stage / "manifest.json").write_bytes(canonical(manifest))
        for file in stage.iterdir():
            with file.open("rb+") as stream:
                os.fsync(stream.fileno())
        dest = root / uid
        os.rename(stage, dest)
        return dest
    except BaseException:
        shutil.rmtree(stage, ignore_errors=True)
        raise


def load_run(path):
    root = Path(path)
    try:

        def safe(name):
            p = root / name
            if p.is_symlink() or not p.is_file():
                raise ValueError(f"unsafe or missing file: {name}")
            return p

        mf = safe("manifest.json")
        if mf.stat().st_size > 1024**2:
            raise ValueError("manifest too large")
        m = strict_loads(mf.read_bytes())
        if m["schema_version"] != 1 or m["status"] not in ("COMPLETED", "FAILED", "CANCELLED"):
            raise ValueError("unknown run version/status")
        expected = {
            "project.json",
            "trajectory.npz",
            "events.jsonl",
            "diagnostics.json",
            "metrics.json",
        }
        if set(m["files"]) != expected:
            raise ValueError("unexpected files")
        for name, info in m["files"].items():
            f = safe(name)
            if (
                f.stat().st_size != info["size"]
                or f.stat().st_size > MAX_BYTES
                or file_hash(f) != info["sha256"]
            ):
                raise ValueError(f"artifact verification failed: {name}")
        if safe("project.json").stat().st_size > 64 * 1024**2 or any(
            safe(name).stat().st_size > 4 * 1024**2 for name in ("diagnostics.json", "metrics.json")
        ):
            raise ValueError("run metadata exceeds budget")
        project = Project.model_validate(strict_loads(safe("project.json").read_bytes()))
        cfg = compile_project(project)
        fields = FIELDS + RIGID_FIELDS if project.backend == "rigid2d" else FIELDS
        if (
            list(cfg.body_ids) != m["body_ids"]
            or hashlib.sha256(cfg.project_bytes).hexdigest() != m["scene_hash"]
        ):
            raise ValueError("project/run identity mismatch")
        with zipfile.ZipFile(safe("trajectory.npz")) as z:
            names = [x.filename for x in z.infolist()]
            if sorted(names) != sorted(k + ".npy" for k in fields):
                raise ValueError("unexpected NPZ members")
            if sum(x.file_size for x in z.infolist()) > MAX_BYTES:
                raise ValueError("NPZ expansion limit exceeded")
            for key in fields:
                with z.open(key + ".npy") as f:
                    ver = np.lib.format.read_magic(f)
                    if ver != (1, 0):
                        raise ValueError("unsupported NPY version")
                    shape, order, dtype = np.lib.format.read_array_header_1_0(f)
                    if (
                        dtype != np.dtype("<f8")
                        or order
                        or list(shape) != m["arrays"][key]["shape"]
                    ):
                        raise ValueError("invalid array header")
                    if (
                        math.prod(shape) * 8 > MAX_BYTES
                        or math.prod(shape) * 8 != z.getinfo(key + ".npy").file_size - f.tell()
                    ):
                        raise ValueError("invalid declared array size")
        with np.load(safe("trajectory.npz"), allow_pickle=False) as data:
            arrays = {k: immutable(data[k]) for k in fields}
        n, t = len(cfg.body_ids), len(arrays["time"])
        if not 1 <= t <= cfg.max_samples or arrays["time"].shape != (t,):
            raise ValueError("invalid sample count")
        for key in fields:
            shape = (
                (t, n, 2)
                if key in ("position", "velocity")
                else (t, 2)
                if key == "momentum"
                else (t, n)
                if key in ("angle", "omega")
                else (t, len(project.constraints))
                if key == "constraint_error"
                else (t,)
            )
            if arrays[key].shape != shape or not np.isfinite(arrays[key]).all():
                raise ValueError("invalid trajectory")
        if arrays["time"][0] != 0 or np.any(np.diff(arrays["time"]) <= 0):
            raise ValueError("invalid time grid")
        if safe("events.jsonl").stat().st_size > 128 * 1024**2:
            raise ValueError("event stream exceeds budget")
        events = tuple(
            canonical(strict_loads(line)) for line in safe("events.jsonl").read_bytes().splitlines()
        )
        uid = m["run_id"]
        if (
            not isinstance(uid, str)
            or len(uid) != 32
            or any(c not in "0123456789abcdef" for c in uid)
        ):
            raise ValueError("invalid run ID")
        diagnostics = strict_loads(safe("diagnostics.json").read_bytes())
        run = RunRecord(
            cfg,
            m["status"],
            **arrays,
            reason=m["reason"],
            events=events,
            run_id=uid,
            solver_diagnostics=diagnostics.get("solver", {}),
            provenance=canonical(
                {"source_revision": m.get("source_revision"), "environment": m["environment"]}
            ),
        )
        validate_record(run)
        if (
            m["start_s"] != float(run.time[0])
            or m["end_s"] != float(run.time[-1])
            or m["configuration_hash"] != m["scene_hash"]
            or m["unit_system"] != project.units
            or Solver.model_validate(m["solver"]) != project.solver
            or m["unsupported_fields"] != (["dissipation"] if run.angle is not None else [])
        ):
            raise ValueError("manifest semantic metadata mismatch")
        if state_digest(run) != m["state_digest"]:
            raise ValueError("semantic state digest mismatch")
        return run
    except (
        OSError,
        ValueError,
        TypeError,
        KeyError,
        AttributeError,
        IndexError,
        EOFError,
        RecursionError,
        zipfile.BadZipFile,
    ) as e:
        raise SimulationError("IO_ERROR", str(e)) from e
