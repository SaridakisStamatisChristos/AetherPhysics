"""Authoritative SI project models. No engine or GUI dependencies."""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

ID = Annotated[str, Field(pattern=r"^[A-Za-z0-9_-]{1,64}$")]
Real = Annotated[float, Field(allow_inf_nan=False, ge=-1e100, le=1e100)]
Positive = Annotated[Real, Field(gt=0)]
Nonnegative = Annotated[Real, Field(ge=0)]
Vec = Annotated[list[Real], Field(min_length=2, max_length=2)]
Unit = Annotated[Real, Field(ge=0, le=1)]


class SimulationError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, validate_default=True)


class World(Model):
    dimension: Literal[2] = 2
    gravity: Vec = Field(default_factory=lambda: [0.0, -9.80665])
    floor: Real | None = None


class Point(Model):
    id: ID
    kind: Literal["point"] = "point"
    mass: Positive
    position: Vec
    velocity: Vec


class Circle(Model):
    type: Literal["circle"] = "circle"
    radius: Positive


class Segment(Model):
    type: Literal["segment"] = "segment"
    a: Vec
    b: Vec
    radius: Positive

    @model_validator(mode="after")
    def distinct(self):
        if self.a == self.b:
            raise ValueError("segment endpoints coincide")
        return self


class Polygon(Model):
    type: Literal["polygon"] = "polygon"
    vertices: Annotated[list[Vec], Field(min_length=3, max_length=64)]

    @model_validator(mode="after")
    def convex(self):
        v = self.vertices
        scale = max(abs(a - b) for x in v for y in v for a, b in zip(x, y))
        if not scale:
            raise ValueError("degenerate polygon")
        # Every non-edge vertex must lie strictly left of each directed edge.
        for i, a in enumerate(v):
            b = v[(i + 1) % len(v)]
            dx, dy = (b[0] - a[0]) / scale, (b[1] - a[1]) / scale
            for j, c in enumerate(v):
                if j in (i, (i + 1) % len(v)):
                    continue
                cross = dx * (c[1] - a[1]) / scale - dy * (c[0] - a[0]) / scale
                if cross <= 1e-12:
                    raise ValueError("polygon must be strictly convex CCW")
        return self


Geometry = Annotated[Circle | Segment | Polygon, Field(discriminator="type")]


class Material(Model):
    restitution: Unit = 0.0
    friction: Nonnegative = 0.5


class Rigid(Model):
    id: ID
    kind: Literal["dynamic", "static", "kinematic"]
    mass: Positive | None = None
    inertia: Positive | None = None
    position: Vec
    velocity: Vec
    angle: Real
    angular_velocity: Real
    geometry: Geometry
    material: Material = Field(default_factory=Material)

    @model_validator(mode="after")
    def mass_policy(self):
        if self.kind == "dynamic":
            if self.mass is None or isinstance(self.geometry, Segment):
                raise ValueError("dynamic mass required; dynamic segments unsupported")
        elif self.mass is not None or self.inertia is not None:
            raise ValueError("non-dynamic mass/inertia must be absent")
        if self.kind == "static" and (any(self.velocity) or self.angular_velocity):
            raise ValueError("static body must not move")
        return self


class ForceBase(Model):
    id: ID


class Constant(ForceBase):
    type: Literal["constant"]
    body: ID
    vector: Vec
    point: Vec | None = None


class Drag(ForceBase):
    type: Literal["linear_drag", "quadratic_drag"]
    body: ID
    c: Nonnegative


class AnchorSpring(ForceBase):
    type: Literal["spring_anchor"]
    body: ID
    anchor: Vec
    k: Nonnegative
    rest_length: Nonnegative
    damping: Nonnegative = 0.0


class PairSpring(ForceBase):
    type: Literal["spring_pair"]
    body: ID
    other: ID
    k: Nonnegative
    rest_length: Nonnegative
    damping: Nonnegative = 0.0


class Sine(ForceBase):
    type: Literal["sinusoidal"]
    body: ID
    amplitude: Vec
    omega: Nonnegative
    phase: Real = 0.0


class Gravity(ForceBase):
    type: Literal["mutual_gravity"]
    G: Positive = 6.67430e-11
    softening: Nonnegative = 0.0
    min_separation: Nonnegative = 0.0


Force = Annotated[
    Constant | Drag | AnchorSpring | PairSpring | Sine | Gravity, Field(discriminator="type")
]


class Joint(Model):
    id: ID
    type: Literal["pin", "pivot", "slide"]
    body: ID
    other: ID | None = None
    anchor: Vec
    other_anchor: Vec
    distance: Nonnegative | None = None
    minimum: Nonnegative | None = None
    maximum: Nonnegative | None = None

    @model_validator(mode="after")
    def limits(self):
        if self.body == self.other:
            raise ValueError("self joint")
        if self.type == "pin":
            if self.distance is None or self.minimum is not None or self.maximum is not None:
                raise ValueError("pin requires only distance")
        elif self.type == "slide":
            if (
                self.minimum is None
                or self.maximum is None
                or self.minimum > self.maximum
                or self.distance is not None
            ):
                raise ValueError("slide requires ordered limits")
        elif any(x is not None for x in (self.distance, self.minimum, self.maximum)):
            raise ValueError("pivot does not take distance limits")
        return self


class Probe(Model):
    id: ID
    body: ID
    quantity: Literal[
        "position.x",
        "position.y",
        "velocity.x",
        "velocity.y",
        "force.x",
        "force.y",
        "acceleration.x",
        "acceleration.y",
    ]


class Solver(Model):
    method: Literal["euler", "semi_implicit", "verlet", "rk4", "RK45", "DOP853", "rigid"]
    dt: Annotated[Real, Field(ge=1e-12, le=1e6)]
    steps: Annotated[int, Field(ge=1, le=10_000_000)]
    sample_stride: Annotated[int, Field(ge=1, le=10_000_000)] = 1
    saved_sample_limit: Annotated[int, Field(ge=10_000, le=100_000)] | None = None
    seed: Annotated[int, Field(ge=0, le=2**64 - 1)] = 0
    atol: Positive = 1e-10
    rtol: Positive = 1e-10
    position_atol: Positive | None = None
    velocity_atol: Positive | None = None
    work_atol: Positive | None = None
    iterations: Annotated[int, Field(ge=1, le=500)] = 20
    collision_slop: Nonnegative = 0.001


class Display(Model):
    theme: Literal["laboratory", "publication"] = "laboratory"
    show_grid: bool = True
    show_trails: bool = True


class Project(Model):
    schema_version: Literal[1] = 1
    project_id: ID
    revision: Annotated[int, Field(ge=0)] = 0
    title: Annotated[str, Field(min_length=1, max_length=256)]
    units: Literal["SI", "dimensionless"] = "SI"
    world: World = Field(default_factory=World)
    backend: Literal["point", "rigid2d"] = "point"
    bodies: Annotated[
        list[Annotated[Point | Rigid, Field(discriminator="kind")]],
        Field(min_length=1, max_length=2000),
    ]
    forces: Annotated[list[Force], Field(max_length=10000)] = Field(default_factory=list)
    constraints: Annotated[list[Joint], Field(max_length=10000)] = Field(default_factory=list)
    probes: Annotated[list[Probe], Field(max_length=10000)] = Field(default_factory=list)
    solver: Solver
    display: Display = Field(default_factory=Display)

    @model_validator(mode="after")
    def semantic(self):
        ids = [x.id for x in self.bodies]
        all_ids = ids + [x.id for x in self.forces + self.constraints + self.probes]
        if len(set(all_ids)) != len(all_ids):
            raise ValueError("duplicate IDs")
        if self.backend == "point":
            if any(not isinstance(x, Point) for x in self.bodies) or self.constraints:
                raise ValueError("point backend requires point bodies and no joints")
            if self.solver.method == "rigid":
                raise ValueError("point backend cannot use rigid solver")
        else:
            if any(not isinstance(x, Rigid) for x in self.bodies) or self.solver.method != "rigid":
                raise ValueError("rigid backend requires rigid bodies and solver")
            if self.world.floor is not None:
                raise ValueError("floor event belongs to point backend")
        if sum(isinstance(f, Gravity) for f in self.forces) > 1:
            raise ValueError("multiple mutual gravity forces")
        for f in self.forces:
            if isinstance(f, Gravity):
                if self.backend != "point":
                    raise ValueError("mutual gravity requires point backend")
                continue
            if f.body not in ids or getattr(f, "other", f.body) not in ids:
                raise ValueError("unresolved force reference")
            if isinstance(f, PairSpring) and f.other == f.body:
                raise ValueError("self spring")
            if isinstance(f, Constant) and f.point is not None and self.backend == "point":
                raise ValueError("offset force requires rigid body")
            if self.backend == "rigid2d" and not isinstance(f, Constant):
                raise ValueError("rigid backend currently supports only constant forces")
            if self.solver.method == "verlet" and (
                isinstance(f, Drag) or getattr(f, "damping", 0) > 0
            ):
                raise ValueError("velocity-dependent force incompatible with Verlet")
        for x in self.constraints + self.probes:
            if x.body not in ids or (getattr(x, "other", None) is not None and x.other not in ids):
                raise ValueError("unresolved joint/probe reference")
        return self


class ValidationReport(Model):
    valid: bool
    issues: list[dict]


def canonical(value) -> bytes:
    if isinstance(value, BaseModel):
        value = value.model_dump(mode="json", exclude_none=True)
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    ).encode("utf-8")


def digest(value) -> str:
    return hashlib.sha256(canonical(value)).hexdigest()


def strict_loads(raw: bytes | str):
    def pairs(items):
        out = {}
        for k, v in items:
            if k in out:
                raise ValueError(f"duplicate JSON key: {k}")
            out[k] = v
        return out

    def reject(s):
        raise ValueError(f"nonfinite JSON value: {s}")

    def finite_float(s):
        value = float(s)
        if not math.isfinite(value):
            reject(s)
        return value

    return json.loads(raw, object_pairs_hook=pairs, parse_constant=reject, parse_float=finite_float)


def validate(value) -> ValidationReport:
    try:
        Project.model_validate(value.model_dump() if isinstance(value, Project) else value)
        return ValidationReport(valid=True, issues=[])
    except ValidationError as e:
        issues = [
            {"path": list(x["loc"]), "message": x["msg"], "type": x["type"]}
            for x in e.errors(include_url=False)
        ]
        return ValidationReport(valid=False, issues=issues)


def load_project(path: str | Path) -> Project:
    try:
        with Path(path).open("rb") as f:
            raw = f.read(64 * 1024**2 + 1)
        if len(raw) > 64 * 1024**2:
            raise SimulationError("RESOURCE_LIMIT", "project exceeds 64 MiB")
        return Project.model_validate(strict_loads(raw.decode("utf-8")))
    except (ValueError, RecursionError) as e:
        raise SimulationError("INVALID_SCHEMA", str(e)) from e
    except OSError as e:
        raise SimulationError("IO_ERROR", str(e)) from e
