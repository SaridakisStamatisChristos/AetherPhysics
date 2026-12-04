"""Monitor Python network boundaries during a natural CLI run; native OS denial separate."""

import sys
import tempfile
from pathlib import Path


def main():
    attempts = []

    def audit(event, args):
        if event.startswith("socket.") and event not in ("socket.__new__", "socket.gethostname"):
            attempts.append(event)
            raise RuntimeError("offline audit denied " + event)

    sys.addaudithook(audit)
    from aetherphysics.cli import main as cli
    from aetherphysics.contracts import canonical
    from aetherphysics.lab_catalogue import example

    with tempfile.TemporaryDirectory() as work:
        root = Path(work)
        scene = root / "scene.json"
        scene.write_bytes(canonical(example("spring")))
        assert cli(["run", str(scene), "--out", str(root / "runs"), "--json"]) == 0
        assert not attempts, attempts
    print(
        "AETHER_OFFLINE=Python audit-hook monitored denial; native OS isolation is a separate Linux gate"
    )


if __name__ == "__main__":
    main()
