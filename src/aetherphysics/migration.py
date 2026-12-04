"""Copy-only schema migration boundary. No future schema is guessed."""

from decimal import Decimal, InvalidOperation
from pathlib import Path

from .contracts import Project, SimulationError, canonical, digest, strict_loads
from .exports import output_file


def steps_for_duration(duration, dt):
    """Decimal input semantics; require an integral fixed-step horizon."""
    try:
        d = Decimal(str(duration))
        h = Decimal(str(dt))
        if not d.is_finite() or not h.is_finite() or d <= 0 or h <= 0:
            raise ValueError("positive finite duration and timestep required")
        n, remainder = divmod(d, h)
        if remainder or n > 10_000_000 or n < 1:
            raise ValueError("duration must be an integral supported number of ticks")
        return int(n)
    except (InvalidOperation, ValueError, ArithmeticError) as exc:
        raise SimulationError("INVALID_SCHEMA", str(exc)) from exc


def migrate_project(source, destination, target_version=1):
    """Validate and canonicalize v1 to a new file, preserving source bytes."""
    source = Path(source)
    destination = Path(destination)
    if source.resolve() == destination.resolve():
        raise SimulationError("IO_ERROR", "migration must write a distinct path")
    if target_version != 1:
        raise SimulationError("UNSUPPORTED_MODEL", "only project schema v1 is supported")
    try:
        with source.open("rb") as f:
            raw = f.read(64 * 1024**2 + 1)
        if len(raw) > 64 * 1024**2:
            raise SimulationError("RESOURCE_LIMIT", "project exceeds migration limit")
        value = strict_loads(raw)
        if not isinstance(value, dict) or value.get("schema_version", 1) != 1:
            raise SimulationError("UNSUPPORTED_MODEL", "unknown source schema version")
        project = Project.model_validate(value)
        with output_file(destination) as temp:
            temp.write_bytes(canonical(project))
        import hashlib

        return {
            "source_version": 1,
            "target_version": 1,
            "source_sha256": hashlib.sha256(raw).hexdigest(),
            "semantic_hash": digest(project),
            "destination": str(destination),
            "changed_source": False,
        }
    except (OSError, ValueError) as exc:
        raise SimulationError("INVALID_SCHEMA", str(exc)) from exc
