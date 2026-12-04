"""Independent consumer and tampering tests for exchange v1."""

import hashlib
import json
import zipfile

import numpy as np
import pytest

from aetherphysics import Project, bundle, export, import_bundle, simulate, state_digest
from aetherphysics.contracts import SimulationError
from aetherphysics.lab_catalogue import example


def external_consumer(path):
    # Independent consumer, no producer parser or envelope generator.
    with zipfile.ZipFile(path) as z:
        envelope = json.loads(z.read("exchange.json"))
        manifest = json.loads(z.read("manifest.json"))
        assert envelope["version"] == 1
        assert envelope["frame"]["axes"] == ["x-right", "y-up"]
        for item, unit in zip(envelope["quantities"], ["s", "m", "m/s"], strict=True):
            assert item["units"] == unit
            assert hashlib.sha256(z.read(item["file"])).hexdigest() == item["checksum"]
        for name, info in manifest["files"].items():
            assert hashlib.sha256(z.read(name)).hexdigest() == info["sha256"]
        return manifest


@pytest.mark.parametrize("kind", ["spring", "collision"])
def test_bundle_independent_1001(tmp_path, kind):
    p = example(kind).model_dump()
    p["solver"].update(steps=1000, sample_stride=1)
    run = simulate(Project.model_validate(p))
    path = tmp_path / "source.aetherbundle"
    bundle(run, path)
    manifest = external_consumer(path)
    restored = import_bundle(path)
    assert len(restored.time) == 1001
    assert manifest["unsupported_fields"] == ([] if kind == "spring" else ["dissipation"])
    assert state_digest(restored) == state_digest(run)
    np.testing.assert_array_equal(restored.position, run.position)
    for field, val in [("version", 2), ("time_basis", {"unit": "ms", "origin": 0})]:
        bad = tmp_path / f"bad-{field}.zip"
        with zipfile.ZipFile(path) as src, zipfile.ZipFile(bad, "w") as dst:
            for name in src.namelist():
                raw = src.read(name)
                if name == "exchange.json":
                    payload = json.loads(raw)
                    payload[field] = val
                    raw = json.dumps(payload).encode()
                dst.writestr(name, raw)
        with pytest.raises(SimulationError):
            import_bundle(bad)


def test_partial_metadata(tmp_path):
    from aetherphysics import CancelToken

    token = CancelToken()
    token.cancel()
    r = simulate(example("spring"), cancel_token=token)
    for fmt in ("csv", "npz", "json", "jsonl", "svg", "png"):
        path = tmp_path / ("partial." + fmt)
        meta = export(r, fmt, path)
        assert meta["status"] == "CANCELLED"
        assert hashlib.sha256(path.read_bytes()).hexdigest() == meta["sha256"]


def test_paired_rollback(tmp_path, monkeypatch):
    from aetherphysics import exports

    r = simulate(example("spring"))
    path = tmp_path / "run.csv"
    side = tmp_path / "run.csv.json"
    export(r, "csv", path)
    before = (path.read_bytes(), side.read_bytes())
    original = exports.os.replace

    def fail(source, target):
        if str(source).endswith("metadata.json"):
            raise OSError("injected commit fault")
        return original(source, target)

    monkeypatch.setattr(exports.os, "replace", fail)
    with pytest.raises(SimulationError):
        export(r, "csv", path, overwrite=True)
    assert (path.read_bytes(), side.read_bytes()) == before
