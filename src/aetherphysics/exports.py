"""Safe CPU scientific artifact export, shared by CLI, SDK and desktop."""

from __future__ import annotations

import csv
import os
import shutil
import stat
import tempfile
import zipfile
from contextlib import contextmanager
from importlib.metadata import version
from pathlib import Path

import numpy as np

from .contracts import Project, SimulationError, canonical, strict_loads
from .sdk import analyze
from .storage import MAX_BYTES, file_hash, load_run, run_fields, seal, state_digest

FORMATS = ("csv", "npz", "json", "jsonl", "svg", "png", "mp4", "bundle")


@contextmanager
def output_file(path, overwrite=False):
    """Same-filesystem staging, atomic commit; no replacement without consent."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and not overwrite:
        raise SimulationError("IO_ERROR", f"output exists: {path}")
    fd, tmp = tempfile.mkstemp(prefix=".aether-", suffix=path.suffix, dir=path.parent)
    os.close(fd)
    tmp = Path(tmp)
    try:
        yield tmp
        if overwrite:
            os.replace(tmp, path)
        else:
            os.link(tmp, path)
            tmp.unlink()
    except OSError as e:
        raise SimulationError("IO_ERROR", str(e)) from e
    finally:
        tmp.unlink(missing_ok=True)


@contextmanager
def paired_output(path, companion, overwrite):
    """Stage both files; roll back a normal commit error; companion verifies final bytes.

    A power failure between two renames cannot be made atomic by the filesystem.
    Readers must require a matching companion digest; a bundle is the single-file alternative.
    """
    path = Path(path)
    companion = Path(companion)
    path.parent.mkdir(parents=True, exist_ok=True)
    lock = path.with_name("." + path.name + ".export-lock")
    try:
        fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        os.close(fd)
    except OSError as exc:
        raise SimulationError("IO_ERROR", "export destination busy") from exc
    try:
        with tempfile.TemporaryDirectory(prefix=".export-", dir=path.parent) as work:
            work = Path(work)
            data = work / ("data" + path.suffix)
            meta = work / "metadata.json"
            yield data, meta
            targets = [(data, path), (meta, companion)]
            backups = []
            committed = []
            for _, target in targets:
                if target.is_symlink() or (target.exists() and not target.is_file()):
                    raise SimulationError("IO_ERROR", "unsafe export destination")
                if target.exists():
                    if not overwrite:
                        raise SimulationError("IO_ERROR", "output exists")
                    backup = work / ("backup-" + str(len(backups)))
                    os.link(target, backup)
                    backups.append((target, backup))
            try:
                for source, target in targets:
                    if overwrite:
                        os.replace(source, target)
                    else:
                        os.link(source, target)
                    committed.append(target)
            except OSError as exc:
                for target in committed:
                    target.unlink(missing_ok=True)
                for target, backup in backups:
                    os.replace(backup, target)
                raise SimulationError("IO_ERROR", "paired export commit failed") from exc
    except OSError as exc:
        raise SimulationError("IO_ERROR", str(exc)) from exc
    finally:
        lock.unlink(missing_ok=True)


def metadata(run, fmt):
    project = Project.model_validate_json(run.config.project_bytes)
    return {
        "schema_version": 1,
        "format": fmt,
        "run_id": run.run_id,
        "status": run.status,
        "reason": run.reason,
        "state_digest": state_digest(run),
        "project_id": project.project_id,
        "scene_revision": project.revision,
        "unit_system": project.units,
        "start": float(run.time[0]),
        "end": float(run.time[-1]),
        "body_ids": list(run.config.body_ids),
        "unsupported_fields": ["dissipation"] if run.angle is not None else [],
        "source": "simulated numerical model, not measured physical data",
    }


def export(run, format, path, view="scene", overwrite=False, **options):
    fmt = format.lower()
    if fmt not in FORMATS:
        raise SimulationError("UNSUPPORTED_MODEL", f"unsupported export format {fmt}")
    path = Path(path)
    if fmt == "bundle":
        return bundle(run, path, overwrite)
    meta = metadata(run, fmt)
    companion = path.with_name(path.name + ".json")
    if companion.exists() and not overwrite:
        raise SimulationError("IO_ERROR", f"metadata output exists: {companion}")
    if path.resolve() == companion.resolve():
        raise SimulationError("IO_ERROR", "output and companion collide")
    with paired_output(path, companion, overwrite) as (tmp, side):
        if fmt == "csv":
            unit = meta["unit_system"]
            names = (
                ["time_s", "body_id", "x_m", "y_m", "vx_m_s", "vy_m_s", "theta_rad", "omega_rad_s"]
                if unit == "SI"
                else ["time", "body_id", "x", "y", "vx", "vy", "theta", "omega"]
            )
            with tmp.open("w", encoding="utf-8", newline="") as f:
                w = csv.writer(f)
                w.writerow(names)
                for k, t in enumerate(run.time):
                    for i, id in enumerate(run.config.body_ids):
                        w.writerow(
                            [
                                float(t),
                                id,
                                *run.position[k, i],
                                *run.velocity[k, i],
                                "" if run.angle is None else float(run.angle[k, i]),
                                "" if run.omega is None else float(run.omega[k, i]),
                            ]
                        )
            meta["columns"] = names
            meta["rows"] = len(run.time) * len(run.config.body_ids)
        elif fmt == "npz":
            with tmp.open("wb") as f:
                np.savez(f, **{k: getattr(run, k) for k in run_fields(run)})
            meta["arrays"] = {
                k: {"shape": list(getattr(run, k).shape), "dtype": "<f8"} for k in run_fields(run)
            }
        elif fmt == "json":
            tmp.write_bytes(
                canonical(
                    {
                        "metadata": meta,
                        "metrics": analyze(
                            run,
                            [
                                "energy",
                                "momentum",
                                "work",
                                "period",
                                "com",
                                "angular_momentum",
                                "orbit",
                                "probes",
                                "contact",
                                "constraints",
                            ],
                        ),
                    }
                )
            )
        elif fmt == "jsonl":
            tmp.write_bytes(b"".join(x + b"\n" for x in run.events))
        elif fmt in ("png", "svg"):
            from .plates import render_image

            meta.update(render_image(run, tmp, fmt, view=view, **options))
        else:
            from .plates import render_video

            meta.update(render_video(run, tmp, **options))
        meta["sha256"] = file_hash(tmp)
        side.write_bytes(canonical(meta))
    return meta


def envelope(run, manifest):
    p = Project.model_validate_json(run.config.project_bytes)
    units = (
        {"time": "s", "position": "m", "velocity": "m/s"}
        if p.units == "SI"
        else {"time": "1", "position": "1", "velocity": "1"}
    )
    quantities = []
    for name in ("time", "position", "velocity"):
        quantities.append(
            {
                "name": name,
                "units": units[name],
                "dtype": "<f8",
                "shape": list(getattr(run, name).shape),
                "file": "trajectory.npz",
                "checksum": manifest["files"]["trajectory.npz"]["sha256"],
            }
        )
    return {
        "format": "aether.exchange",
        "version": 1,
        "producer": "AetherPhysics",
        "producer_version": version("aetherphysics"),
        "source_revision": manifest.get("source_revision"),
        "kind": "mechanical_trajectory",
        "run_id": run.run_id,
        "time_basis": {"unit": units["time"], "origin": 0},
        "frame": {
            "dimension": 2,
            "handedness": "right",
            "axes": ["x-right", "y-up"],
            "origin": "world",
        },
        "quantities": quantities,
        "required_capabilities": ["planar_trajectory_v1"],
        "extensions": {
            "scholar": {
                "description": "simulated numerical experiment",
                "project_id": p.project_id,
                "status": run.status,
                "state_digest": state_digest(run),
            },
            "grid": {
                "ports": {"effort": "force", "flow": "velocity", "power": "effort dot flow"},
                "coupling": "file-only; live coupling not implemented",
            },
            "mathstudio": {"descriptor": "q'=v, v'=F/m for point backend", "backend": p.backend},
        },
        "provenance": {
            "scene_hash": manifest["scene_hash"],
            "unit_system": p.units,
            "measured": False,
        },
    }


def bundle(run, path, overwrite=False):
    with tempfile.TemporaryDirectory() as work:
        root = seal(run, work)
        manifest = strict_loads((root / "manifest.json").read_bytes())
        exchange = envelope(run, manifest)
        with (
            output_file(path, overwrite) as tmp,
            zipfile.ZipFile(tmp, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z,
        ):
            for f in sorted(root.iterdir()):
                info = zipfile.ZipInfo(f.name, (1980, 1, 1, 0, 0, 0))
                info.compress_type = zipfile.ZIP_DEFLATED
                info.external_attr = 0o100644 << 16
                with f.open("rb") as src, z.open(info, "w", force_zip64=True) as dst:
                    shutil.copyfileobj(src, dst, 1024**2)
            info = zipfile.ZipInfo("exchange.json", (1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            z.writestr(info, canonical(exchange))
    return {
        "format": "bundle",
        "sha256": file_hash(path),
        "run_id": run.run_id,
        "status": run.status,
    }


def validate_exchange(exchange, run, manifest):
    if (
        not isinstance(exchange, dict)
        or exchange.get("format") != "aether.exchange"
        or type(exchange.get("version")) is not int
        or exchange.get("version") != 1
    ):
        raise SimulationError("INVALID_SCHEMA", "unsupported exchange format/version")
    if exchange.get("run_id") != run.run_id:
        raise SimulationError("INVALID_SCHEMA", "exchange run identity mismatch")
    expected = envelope(run, manifest)
    if exchange.get("required_capabilities") != ["planar_trajectory_v1"]:
        raise SimulationError("UNSUPPORTED_MODEL", "unsupported required exchange capability")
    for field in ("kind", "time_basis", "frame", "quantities", "provenance", "source_revision"):
        if exchange.get(field) != expected[field]:
            raise SimulationError("INVALID_SCHEMA", f"exchange {field} mismatch")


def import_bundle(path, output_dir=None):
    """Validate all bytes before optionally materializing an immutable run."""
    expected = {
        "manifest.json",
        "project.json",
        "trajectory.npz",
        "events.jsonl",
        "metrics.json",
        "diagnostics.json",
        "exchange.json",
    }
    try:
        with tempfile.TemporaryDirectory() as work:
            root = Path(work) / "run"
            root.mkdir()
            with zipfile.ZipFile(path) as z:
                infos = z.infolist()
                if len(infos) != len(expected) or {i.filename for i in infos} != expected:
                    raise ValueError("unexpected, duplicate or unsafe bundle member")
                if sum(i.file_size for i in infos) > MAX_BYTES + 256 * 1024**2:
                    raise ValueError("bundle exceeds expansion limit")
                for i in infos:
                    if i.is_dir() or stat.S_ISLNK(i.external_attr >> 16):
                        raise ValueError("unsafe bundle member")
                    cap = (
                        MAX_BYTES
                        if i.filename == "trajectory.npz"
                        else 128 * 1024**2
                        if i.filename == "events.jsonl"
                        else 64 * 1024**2
                        if i.filename == "project.json"
                        else 4 * 1024**2
                    )
                    if i.file_size > cap:
                        raise ValueError("bundle member exceeds limit")
                    if shutil.disk_usage(root).free < i.file_size + 16 * 1024**2:
                        raise SimulationError("RESOURCE_LIMIT", "insufficient import disk reserve")
                    with z.open(i) as src, (root / i.filename).open("wb") as dst:
                        shutil.copyfileobj(src, dst, 1024**2)
            exchange = strict_loads((root / "exchange.json").read_bytes())
            (root / "exchange.json").unlink()
            run = load_run(root)
            manifest = strict_loads((root / "manifest.json").read_bytes())
            validate_exchange(exchange, run, manifest)
            if output_dir is not None:
                seal(run, output_dir)
            return run
    except (
        ValueError,
        OSError,
        zipfile.BadZipFile,
        TypeError,
        KeyError,
        RecursionError,
        EOFError,
    ) as e:
        raise SimulationError("IO_ERROR", str(e)) from e
