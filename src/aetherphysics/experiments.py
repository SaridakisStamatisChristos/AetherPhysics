"""Safe scalar parameter sweeps; explicit result and failure accounting."""

from __future__ import annotations

import hashlib
import math
import os
import tempfile
from pathlib import Path

from .contracts import Project, SimulationError, canonical
from .sdk import analyze, simulate
from .storage import seal, state_digest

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
    values = list(values)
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
            run = simulate(p, cancel_token=cancel_token)
            row.update(
                status=run.status,
                digest=state_digest(run),
                reason=run.reason,
                metrics=analyze(run, ["energy", "period"]),
            )
            if root is not None:
                paths.append({"index": i, "path": seal(run, root).name})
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
