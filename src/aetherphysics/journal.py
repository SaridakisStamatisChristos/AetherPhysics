"""Durable sampled-state journal, independent of the final portable NPZ."""

from __future__ import annotations

import hashlib
import math
import os
import shutil
import tempfile
import zipfile
from dataclasses import replace
from pathlib import Path
from uuid import uuid4

import numpy as np

from .contracts import Project, SimulationError, canonical, strict_loads
from .core import RunRecord, compile_project, immutable
from .storage import (
    FIELDS,
    MAX_BYTES,
    RIGID_FIELDS,
    capture_provenance,
    file_hash,
    seal,
    validate_record,
)


def atomic_bytes(path, data):
    fd, name = tempfile.mkstemp(prefix=".write-", dir=path.parent)
    tmp = Path(name)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


class Journal:
    """Single writer; only checkpointed, checksummed chunks are recoverable."""

    def __init__(self, config, output_dir):
        self.config = config
        self.root = Path(output_dir)
        self.root.mkdir(parents=True, exist_ok=True)
        self.id = uuid4().hex
        self.path = self.root / (".journal-" + self.id)
        self.path.mkdir()
        project = Project.model_validate_json(config.project_bytes)
        self.fields = FIELDS + RIGID_FIELDS if project.backend == "rigid2d" else FIELDS
        self.provenance = capture_provenance(project.backend == "rigid2d")
        planned = (
            config.max_samples * 8 * (12 * len(config.body_ids) + len(project.constraints) + 10)
        )
        if shutil.disk_usage(self.root).free < 2 * planned + 16 * 1024**2:
            self.path.rmdir()
            raise SimulationError("RESOURCE_LIMIT", "insufficient journal and seal disk reserve")
        atomic_bytes(self.path / "project.json", config.project_bytes)
        self.pending = []
        self.chunks = []
        self.total = 0
        self.last = -1.0
        self.events = ()
        self.event_cursor = 0
        self.event_bytes = 0
        self.event_hash = hashlib.sha256()
        self.failed = False
        self.checkpoint()

    def checkpoint(self):
        atomic_bytes(
            self.path / "checkpoint.json",
            canonical(
                {
                    "version": 1,
                    "run_id": self.id,
                    "status": "RUNNING",
                    "scene_hash": hashlib.sha256(self.config.project_bytes).hexdigest(),
                    "chunks": self.chunks,
                    "event_bytes": self.event_bytes,
                    "event_hash": self.event_hash.hexdigest(),
                    "provenance": strict_loads(self.provenance),
                }
            ),
        )

    def sample(self, row, events=()):
        if set(row) != set(self.fields):
            raise SimulationError("INVALID_SCHEMA", "journal field mismatch")
        t = float(row["time"])
        if t <= self.last or self.total >= self.config.max_samples:
            raise SimulationError("RESOURCE_LIMIT", "invalid journal sample count or time")
        if not all(np.isfinite(v).all() for v in row.values()):
            raise SimulationError("NUMERIC_FAILURE", "nonfinite journal sample")
        self.last = t
        self.total += 1
        self.pending.append({k: np.array(v, dtype="<f8", copy=True) for k, v in row.items()})
        self.events = tuple(events[self.event_cursor :])
        if self.total == 1 or len(self.pending) >= 64:
            self.flush()

    def flush(self):
        if self.failed:
            raise SimulationError("IO_ERROR", "journal writer failed; recover committed prefix")
        try:
            self._flush()
        except (OSError, SimulationError, ValueError) as exc:
            self.failed = True
            raise SimulationError(
                "IO_ERROR", "journal checkpoint failed; recover committed prefix"
            ) from exc

    def _flush(self):
        if not self.pending and not self.events:
            return
        name = f"chunk-{len(self.chunks):06d}.npz"
        dest = self.path / name
        tmp = dest.with_suffix(".tmp")
        if shutil.disk_usage(self.root).free < 16 * 1024**2:
            raise SimulationError("RESOURCE_LIMIT", "journal disk reserve exhausted")
        if self.pending:
            with tmp.open("wb") as stream:
                np.savez(stream, **{k: np.stack([r[k] for r in self.pending]) for k in self.fields})
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(tmp, dest)
        with (self.path / "events.jsonl").open("ab") as stream:
            for event in self.events:
                stream.write(event + b"\n")
                self.event_hash.update(event + b"\n")
            stream.flush()
            os.fsync(stream.fileno())
            self.event_bytes = stream.tell()
        self.event_cursor += len(self.events)
        self.events = ()
        if self.pending:
            self.chunks.append(
                {"name": name, "size": dest.stat().st_size, "sha256": file_hash(dest)}
            )
        self.checkpoint()
        self.pending.clear()

    def finish(self, run):
        if self.failed:
            raise SimulationError("IO_ERROR", "journal writer failed; recover committed prefix")
        self.events = tuple(run.events[self.event_cursor :])
        self.flush()
        result = replace(run, run_id=self.id)
        seal(result, self.root)
        shutil.rmtree(self.path)
        return result


def recover_journal(path, output_dir):
    """Recover a stopped process's committed samples; never resume or claim completion."""
    root = Path(path)
    try:
        if root.is_symlink() or not root.is_dir():
            raise ValueError("invalid journal directory")

        def safe(name):
            item = root / name
            if item.is_symlink() or not item.is_file():
                raise ValueError("missing or unsafe journal file")
            return item

        project_path = safe("project.json")
        if project_path.stat().st_size > 64 * 1024**2:
            raise ValueError("journal project too large")
        raw = project_path.read_bytes()
        checkpoint_path = safe("checkpoint.json")
        if checkpoint_path.stat().st_size > 4 * 1024**2 or len(raw) > 64 * 1024**2:
            raise ValueError("journal metadata too large")
        meta = strict_loads(checkpoint_path.read_bytes())
        if meta["version"] != 1 or meta["status"] != "RUNNING":
            raise ValueError("unknown journal version/state")
        if hashlib.sha256(raw).hexdigest() != meta["scene_hash"]:
            raise ValueError("journal project hash mismatch")
        cfg = compile_project(strict_loads(raw))
        project = Project.model_validate_json(raw)
        fields = FIELDS + RIGID_FIELDS if project.backend == "rigid2d" else FIELDS
        arrays: dict[str, list[np.ndarray]] = {k: [] for k in fields}
        total = 0
        for i, item in enumerate(meta["chunks"]):
            name = f"chunk-{i:06d}.npz"
            if i >= cfg.max_samples or item["name"] != name:
                raise ValueError("invalid chunk sequence")
            file = safe(name)
            total += file.stat().st_size
            if (
                total > MAX_BYTES
                or file.stat().st_size != item["size"]
                or file_hash(file) != item["sha256"]
            ):
                raise ValueError("journal chunk hash/size mismatch")
            with zipfile.ZipFile(file) as archive:
                if sorted(archive.namelist()) != sorted(k + ".npy" for k in fields):
                    raise ValueError("invalid chunk members")
                if sum(x.file_size for x in archive.infolist()) > file.stat().st_size:
                    raise ValueError("compressed journal chunks unsupported")
                for k in fields:
                    with archive.open(k + ".npy") as stream:
                        if np.lib.format.read_magic(stream) != (1, 0):
                            raise ValueError("invalid chunk header")
                        shape, order, dtype = np.lib.format.read_array_header_1_0(stream)
                        if (
                            order
                            or dtype != np.dtype("<f8")
                            or math.prod(shape) * 8
                            != archive.getinfo(k + ".npy").file_size - stream.tell()
                        ):
                            raise ValueError("invalid chunk array")
            with np.load(file, allow_pickle=False) as data:
                for k in fields:
                    arrays[k].append(data[k])
        if not arrays["time"]:
            raise ValueError("journal has no committed sample")
        values = {k: immutable(np.concatenate(v, axis=0)) for k, v in arrays.items()}
        n = len(cfg.body_ids)
        count = len(values["time"])
        if not 1 <= count <= cfg.max_samples:
            raise ValueError("invalid recovered sample count")
        for k, a in values.items():
            shape = (
                (count, n, 2)
                if k in ("position", "velocity")
                else (count, 2)
                if k == "momentum"
                else (count, n)
                if k in ("angle", "omega")
                else (count, len(project.constraints))
                if k == "constraint_error"
                else (count,)
            )
            if a.shape != shape or not np.isfinite(a).all():
                raise ValueError("invalid recovered array")
        if values["time"][0] != 0 or np.any(np.diff(values["time"]) <= 0):
            raise ValueError("invalid recovered time")
        size = meta["event_bytes"]
        if not isinstance(size, int) or not 0 <= size <= 128 * 1024**2:
            raise ValueError("invalid journal event length")
        with safe("events.jsonl").open("rb") as stream:
            raw_events = stream.read(size)
        if len(raw_events) != size or hashlib.sha256(raw_events).hexdigest() != meta["event_hash"]:
            raise ValueError("truncated event journal")
        events = tuple(canonical(strict_loads(line)) for line in raw_events.splitlines())
        run = RunRecord(
            cfg,
            "FAILED",
            **values,
            reason="interrupted process; recovered checkpoint",
            events=events,
            run_id=meta["run_id"],
            provenance=canonical(
                meta.get(
                    "provenance",
                    {
                        "source_revision": None,
                        "environment": {"origin": "unrecorded legacy journal"},
                    },
                )
            ),
        )
        validate_record(run)
        seal(run, output_dir)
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
    ) as exc:
        raise SimulationError("IO_ERROR", str(exc)) from exc
