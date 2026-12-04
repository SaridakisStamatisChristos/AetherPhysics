import json
import subprocess
import sys
from pathlib import Path

from aetherphysics import simulate, state_digest
from aetherphysics.lab_catalogue import example


def test_cli_full_workflow(tmp_path):
    def command(*args):
        p = subprocess.run(
            [sys.executable, "-m", "aetherphysics", *map(str, args)],
            cwd=tmp_path,
            capture_output=True,
            text=True,
            check=True,
        )
        return json.loads(p.stdout)

    assert len(command("examples", "list")) >= 12
    scene = tmp_path / "spring example.json"
    command("examples", "copy", "spring", "--out", scene)
    assert command("validate", scene)["valid"]
    result = command("run", scene, "--out", tmp_path / "runs", "--json")
    assert result["state_digest"] == state_digest(simulate(example("spring")))
    run = Path(result["path"])
    assert command("compare", run, run)["position_rms"] == 0
    assert "energy" in command("analyze", run, "--metric", "energy")
    command("export", run, "--format", "csv", "--out", tmp_path / "data.csv")
    bundle = tmp_path / "data.aetherbundle"
    command("bundle", run, "--out", bundle)
    assert command("import", bundle)["state_digest"] == result["state_digest"]
    assert command("doctor", "--json")["python"]
