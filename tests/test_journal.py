import subprocess
import sys

import pytest

from aetherphysics import load_run, simulate, state_digest
from aetherphysics.contracts import SimulationError
from aetherphysics.journal import recover_journal
from aetherphysics.lab_catalogue import example


@pytest.mark.parametrize("name", ["spring", "projectile", "collision"])
def test_streaming_parity(tmp_path, name):
    scene = example(name)
    run = simulate(scene, output_dir=tmp_path)
    assert state_digest(run) == state_digest(simulate(scene))
    assert state_digest(load_run(tmp_path / run.run_id)) == state_digest(run)
    assert not list(tmp_path.glob(".journal-*"))


def test_process_death_recovery(tmp_path):
    code = """
import os, sys
from aetherphysics import simulate
from aetherphysics.lab_catalogue import example
def progress(i, y):
    if i >= 300:
        os._exit(17)
simulate(example("spring"), output_dir=sys.argv[1], on_progress=progress)
"""
    proc = subprocess.run([sys.executable, "-c", code, str(tmp_path)], check=False)
    assert proc.returncode == 17
    [journal] = tmp_path.glob(".journal-*")
    run = recover_journal(journal, tmp_path / "recovered")
    assert run.status == "FAILED"
    assert 0 < run.time[-1] < 10
    assert state_digest(load_run(tmp_path / "recovered" / run.run_id)) == state_digest(run)
    chunk = next(journal.glob("chunk-*.npz"))
    chunk.write_bytes(b"damaged")
    with pytest.raises(SimulationError):
        recover_journal(journal, tmp_path / "other")
