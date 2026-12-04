"""Public metric metadata contract; numerical payload remains backward compatible."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class Metric(BaseModel):
    model_config = ConfigDict(extra="allow", strict=True)
    support: Literal["supported", "estimated", "unsupported"]
    units: str | None = None
    algorithm_revision: Literal["aetherphysics.metrics.v1"] = "aetherphysics.metrics.v1"
    sample_count: int = Field(ge=0)
    scope: str = "run"
    normalization: str = "none; physical or explicitly dimensionless values"
    warnings: list[str] = Field(default_factory=list)


def metric_record(payload, sample_count, scope="run"):
    values = dict(payload)
    values.setdefault("units", values.get("unit"))
    values.setdefault("scope", scope)
    values.setdefault("sample_count", sample_count)
    if "warning" in values:
        values.setdefault("warnings", [values["warning"]])
    return Metric.model_validate(values).model_dump(mode="json")
