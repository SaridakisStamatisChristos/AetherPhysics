"""Prove independent scientific fixtures reject three explicit kernel mutations."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MUTATIONS = [
    (
        "force_sign",
        "mechanics.py",
        "force = gravity_force + k[:, None] * d",
        "force = gravity_force - k[:, None] * d",
        "test_point.py",
        "test_convergence",
    ),
    (
        "double_gravity",
        "mechanics.py",
        "force = m[:, None] * g",
        "force = 2 * m[:, None] * g",
        "test_point.py",
        "test_free_fall",
    ),
    (
        "missing_impulse",
        "rigid2d.py",
        "impulse = np.asarray(tuple(arbiter.total_impulse))",
        "impulse = np.zeros(2)",
        "test_final_science.py",
        "test_impact_impulse",
    ),
]


def main():
    rows = []
    for name, module, old, new, test, selector in MUTATIONS:
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            shutil.copytree(ROOT / "src", root / "src")
            shutil.copytree(ROOT / "tests", root / "tests")
            shutil.copytree(ROOT / "examples", root / "examples")
            path = root / "src" / "aetherphysics" / module
            data = path.read_text(encoding="utf-8")
            assert data.count(old) == 1, name
            path.write_text(data.replace(old, new), encoding="utf-8")
            env = {**os.environ, "PYTHONPATH": str(root / "src")}
            command = [
                sys.executable,
                "-m",
                "pytest",
                "-q",
                str(root / "tests" / test),
                "-k",
                selector,
            ]
            proc = subprocess.run(
                command, cwd=root, env=env, capture_output=True, text=True, timeout=120, check=False
            )
            print(proc.stdout, flush=True)
            if (
                proc.returncode != 1
                or "failed" not in proc.stdout
                or "ERROR collecting" in proc.stdout
            ):
                raise RuntimeError(
                    f"mutation {name} not rejected by scientific assertion: {proc.returncode}\n{proc.stderr}"
                )
            rows.append(
                {
                    "mutation": name,
                    "module": module,
                    "selected_test": selector,
                    "exit_code": proc.returncode,
                    "observed": "rejected",
                }
            )
    print("AETHER_MUTATIONS=" + json.dumps(rows))


if __name__ == "__main__":
    main()
