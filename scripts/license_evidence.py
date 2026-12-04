"""Capture actual installed distributions, hashes and license bytes without guessing SPDX."""

import hashlib
import json
import platform
import re
import sys
from importlib.metadata import distributions
from pathlib import Path


def main():
    root = Path(sys.argv[1])
    root.mkdir(parents=True, exist_ok=True)
    inventory = []
    for dist in sorted(distributions(), key=lambda d: d.metadata["Name"].lower()):
        name = dist.metadata["Name"]
        safe_name = re.sub(r"[^a-zA-Z0-9_.-]", "_", name)
        licenses = []
        for entry in dist.files or []:
            parts = entry.parts
            if ".." in parts or not any(
                "license" in p.lower() or p.lower().startswith(("copying", "notice")) for p in parts
            ):
                continue
            path = Path(dist.locate_file(entry))
            if not path.is_file() or path.stat().st_size > 8 * 1024**2:
                continue
            raw = path.read_bytes()
            digest = hashlib.sha256(raw).hexdigest()
            target = root / "texts" / safe_name / (digest[:16] + "-" + path.name)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(raw)
            licenses.append(
                {
                    "installed_path": str(entry),
                    "sha256": digest,
                    "artifact": str(target.relative_to(root)),
                }
            )
        expression = str(dist.metadata.get("License-Expression") or "")
        declared = str(dist.metadata.get("License") or "")
        classifiers = [
            s for s in dist.metadata.get_all("Classifier", []) if s.startswith("License ::")
        ]
        inventory.append(
            {
                "name": name,
                "version": dist.version,
                "expression": expression,
                "declared": declared,
                "classifiers": classifiers,
                "files": licenses,
                "disposition": "owner license unassigned"
                if name.lower() == "aetherphysics"
                else "metadata and bundled text require review",
            }
        )
    tag = f"{platform.system().lower()}-{sys.version_info.major}.{sys.version_info.minor}"
    locked = json.loads(Path("requirements", tag + "-full.json").read_text(encoding="utf-8"))

    def norm(name):
        return re.sub(r"[-_.]+", "-", name).lower()

    installed = {norm(row["name"]): row["version"] for row in inventory}
    for row in locked:
        assert installed.get(norm(row["name"])) == row["version"], row["name"]
    lock_names = {norm(row["name"]) for row in locked}
    extra = sorted(set(installed) - lock_names)
    assert set(extra) <= {"pip", "aetherphysics"}, extra
    result = {
        "platform": tag,
        "installed": inventory,
        "bootstrap_or_application": extra,
        "lock_parity": True,
        "license_review": "collected, not legal certification",
    }
    (root / "installed-inventory.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(
        "AETHER_LICENSE_INVENTORY="
        + json.dumps(
            {
                "platform": tag,
                "count": len(inventory),
                "extra": extra,
                "missing_declared_and_files": [
                    r["name"]
                    for r in inventory
                    if not any((r["expression"], r["declared"], r["classifiers"], r["files"]))
                ],
            }
        )
    )


if __name__ == "__main__":
    main()
