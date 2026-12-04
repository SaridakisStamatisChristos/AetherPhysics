"""Installed, original laboratory presets."""

from importlib.resources import files

from .contracts import Project, strict_loads


def catalogue():
    return strict_loads(files("aetherphysics").joinpath("labs", "catalogue.json").read_bytes())


def example(id):
    if id not in {x["id"] for x in catalogue()}:
        raise ValueError("unknown laboratory")
    return Project.model_validate(
        strict_loads(files("aetherphysics").joinpath("labs", id + ".aphys.json").read_bytes())
    )
