"""Explicit maintainer-only binary-wheel resolution; never runs on application startup."""

import argparse
import email
import hashlib
import json
import platform
import subprocess
import sys
import tomllib
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    tag = f"{platform.system().lower()}-{sys.version_info.major}.{sys.version_info.minor}"
    for mode in ("base", "full"):
        req = list(project["project"]["dependencies"]) + ["setuptools>=75", "wheel"]
        if mode == "full":
            for extra in ("rigid", "gui", "export", "test"):
                req.extend(project["project"]["optional-dependencies"][extra])
        wheelhouse = args.out / (tag + "-" + mode + "-wheels")
        wheelhouse.mkdir(exist_ok=False)
        subprocess.run(
            [
                sys.executable,
                "-m",
                "pip",
                "download",
                "--only-binary=:all:",
                "--dest",
                str(wheelhouse),
                *req,
            ],
            check=True,
        )
        inventory = []
        for path in sorted(wheelhouse.glob("*.whl")):
            with zipfile.ZipFile(path) as wheel:
                meta = next(n for n in wheel.namelist() if n.endswith(".dist-info/METADATA"))
                info = email.message_from_bytes(
                    wheel.read(meta),
                    policy=__import__("email.policy", fromlist=["default"]).default,
                )
                licenses = [
                    n
                    for n in wheel.namelist()
                    if "/licenses/" in n
                    or n.split("/")[-1].lower().startswith(("license", "copying", "notice"))
                ]
            with path.open("rb") as f:
                digest = hashlib.file_digest(f, "sha256").hexdigest()
            inventory.append(
                {
                    "name": info["Name"],
                    "version": info["Version"],
                    "filename": path.name,
                    "sha256": digest,
                    "license": str(
                        info.get("License-Expression") or info.get("License") or "NOASSERTION"
                    ),
                    "license_files": licenses,
                    "source": "https://pypi.org/project/"
                    + info["Name"]
                    + "/"
                    + info["Version"]
                    + "/",
                }
            )
        inventory.sort(key=lambda v: v["name"].lower())
        lock = "".join(
            f"{v['name']}=={v['version']} --hash=sha256:{v['sha256']}\n" for v in inventory
        )
        name = tag + "-" + mode
        (args.out / (name + ".txt")).write_text(lock, encoding="utf-8")
        (args.out / (name + ".json")).write_text(json.dumps(inventory, indent=2), encoding="utf-8")
        for item in inventory:
            print(
                "AETHER_WHEEL=" + json.dumps({"tag": name, **item}, separators=(",", ":")),
                flush=True,
            )
        print("AETHER_LOCK_COUNT=" + json.dumps({"tag": name, "count": len(inventory)}), flush=True)


if __name__ == "__main__":
    main()
