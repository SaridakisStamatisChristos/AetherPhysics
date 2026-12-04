"""Safe scalar parameter sweeps; explicit result and failure accounting."""

from __future__ import annotations

import hashlib
import math
import os
import tempfile
from itertools import islice
from pathlib import Path

from .contracts import Project, SimulationError, canonical
from .sdk import analyze, simulate
from .storage import state_digest

ALLOWED = {
    "bodies": {"mass", "inertia", "angle", "angular_velocity"},
    "forces": {
        "k",
        "c",
        "damping",
        "rest_length",
        "omega",
        "phase",
        "G",
        "softening",
        "min_separation",
    },
    "constraints": {"distance", "minimum", "maximum"},
    "solver": {"dt", "atol", "rtol"},
}


def parameterized(scene, path, value):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise SimulationError("INVALID_SCHEMA", "sweep values must be finite scalar numbers")
    data = scene.model_dump(mode="json")
    parts = path.split(".")
    if len(parts) == 2 and parts[0] == "solver" and parts[1] in ALLOWED["solver"]:
        target = data["solver"]
        field = parts[1]
    elif (
        len(parts) == 3
        and parts[0] in ("bodies", "forces", "constraints")
        and parts[2] in ALLOWED[parts[0]]
    ):
        target = next((x for x in data[parts[0]] if x["id"] == parts[1]), None)
        field = parts[2]
        if target is None or field not in target or target[field] is None:
            raise SimulationError("INVALID_SCHEMA", "unknown or inapplicable parameter")
    else:
        raise SimulationError("INVALID_SCHEMA", "use a supported stable-ID scalar parameter path")
    target[field] = float(value)
    data["revision"] += 1
    try:
        return Project.model_validate(data)
    except ValueError as e:
        raise SimulationError("INVALID_SCHEMA", str(e)) from e


def sweep(scene, parameter, values, output_dir=None, cancel_token=None):
    values = list(islice(values, 257))
    if not 1 <= len(values) <= 256:
        raise SimulationError("RESOURCE_LIMIT", "sweep must have 1–256 members")
    if any(
        isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v)
        for v in values
    ):
        raise SimulationError("INVALID_SCHEMA", "all requested values must be finite scalars")
    rows = []
    paths = []
    status = "COMPLETED"
    root = None
    if output_dir is not None:
        parent = Path(output_dir)
        parent.mkdir(parents=True, exist_ok=True)
        root = Path(tempfile.mkdtemp(prefix="sweep-", dir=parent))
    for i, value in enumerate(values):
        if cancel_token and cancel_token.cancelled:
            status = "CANCELLED"
            break
        row = {"index": i, "value": value}
        try:
            p = parameterized(scene, parameter, value)
            run = simulate(p, output_dir=root, cancel_token=cancel_token)
            row.update(
                status=run.status,
                digest=state_digest(run),
                reason=run.reason,
                metrics=analyze(run, ["energy", "period"]),
            )
            if root is not None:
                paths.append({"index": i, "path": run.run_id})
            if run.status == "CANCELLED":
                status = "CANCELLED"
        except (SimulationError, ValueError) as e:
            row.update(status="FAILED", reason=str(e))
        rows.append(row)
        if status == "CANCELLED":
            break
    if status == "COMPLETED" and any(x["status"] != "COMPLETED" for x in rows):
        status = "PARTIAL"
    semantic = {"parameter": parameter, "values": values, "status": status, "rows": rows}
    result = {**semantic, "digest": hashlib.sha256(canonical(semantic)).hexdigest(), "runs": paths}
    if root is not None:
        tmp = root / "summary.tmp"
        tmp.write_bytes(canonical(result))
        os.replace(tmp, root / "summary.json")
        result["path"] = str(root)
    return result


def sweep_grid(scene, grid, output_dir=None, cancel_token=None, seed_policy="fixed", rank=None):
    """Bounded Cartesian grid in insertion order, with explicit seed and failure policy."""
    from itertools import product

    if not isinstance(grid, dict) or not grid or len(grid) > 16:
        raise SimulationError("INVALID_SCHEMA", "grid requires 1–16 parameter axes")
    axes = list(grid)
    values = []
    count = 1
    for axis in axes:
        if not isinstance(axis, str):
            raise SimulationError("INVALID_SCHEMA", "grid axes must be parameter paths")
        try:
            axis_values = list(islice(grid[axis], 257))
        except TypeError as exc:
            raise SimulationError("INVALID_SCHEMA", "axis values must be iterable") from exc
        count *= len(axis_values)
        if not 1 <= count <= 256:
            raise SimulationError("RESOURCE_LIMIT", "Cartesian grid exceeds 256 members")
        if any(
            isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v)
            for v in axis_values
        ):
            raise SimulationError("INVALID_SCHEMA", "grid values must be finite scalar numbers")
        values.append(axis_values)
    if seed_policy not in ("fixed", "increment"):
        raise SimulationError("INVALID_SCHEMA", "unknown seed policy")
    if rank not in (None, "period", "energy.final"):
        raise SimulationError("INVALID_SCHEMA", "unsupported ranking metric")
    root = None
    if output_dir is not None:
        parent = Path(output_dir)
        parent.mkdir(parents=True, exist_ok=True)
        root = Path(tempfile.mkdtemp(prefix="grid-", dir=parent))
    rows = []
    paths = []
    status = "COMPLETED"
    for i, member in enumerate(product(*values)):
        if cancel_token and cancel_token.cancelled:
            status = "CANCELLED"
            break
        row = {"index": i, "parameters": dict(zip(axes, member, strict=True))}
        try:
            p = scene
            for axis, value in zip(axes, member, strict=True):
                p = parameterized(p, axis, value)
            if seed_policy == "increment":
                data = p.model_dump()
                data["solver"]["seed"] = (scene.solver.seed + i) % 2**64
                p = Project.model_validate(data)
            row["seed"] = p.solver.seed
            run = simulate(p, output_dir=root, cancel_token=cancel_token)
            row.update(
                status=run.status,
                reason=run.reason,
                digest=state_digest(run),
                metrics=analyze(run, ["energy", "period"]),
            )
            if root is not None:
                paths.append({"index": i, "path": run.run_id})
            if run.status == "CANCELLED":
                status = "CANCELLED"
        except (SimulationError, ValueError) as exc:
            row.update(status="FAILED", reason=str(exc))
        rows.append(row)
        if status == "CANCELLED":
            break
    if status == "COMPLETED" and any(row["status"] != "COMPLETED" for row in rows):
        status = "PARTIAL"
    ranking = []
    if rank is not None:
        for row in rows:
            if row["status"] != "COMPLETED":
                continue
            metric = (
                row["metrics"]["period"].get("value")
                if rank == "period"
                else row["metrics"]["energy"]["final"]
            )
            if metric is not None:
                ranking.append({"index": row["index"], "value": metric})
        ranking.sort(key=lambda x: (x["value"], x["index"]))
    semantic = {
        "axes": axes,
        "grid": values,
        "seed_policy": seed_policy,
        "status": status,
        "rows": rows,
        "rank": rank,
        "ranking": ranking,
    }
    result = {**semantic, "digest": hashlib.sha256(canonical(semantic)).hexdigest(), "runs": paths}
    if root is not None:
        tmp = root / "summary.tmp"
        tmp.write_bytes(canonical(result))
        os.replace(tmp, root / "summary.json")
        result["path"] = str(root)
    return result
