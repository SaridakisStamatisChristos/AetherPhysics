"""Collect machine evidence on an actual logged-in desktop, not offscreen CI."""

import argparse
import json
import os
import platform
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
from PySide6.QtWidgets import QApplication

from aetherphysics import Project
from aetherphysics.gui import Studio
from aetherphysics.lab_catalogue import example


def pump(app, predicate, timeout=30):
    end = time.monotonic() + timeout
    while not predicate() and time.monotonic() < end:
        app.processEvents()
        time.sleep(0.001)
    app.processEvents()
    if not predicate():
        raise RuntimeError("Qt worker timed out")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--video", action="store_true")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    root = args.out.resolve()
    app = QApplication.instance() or QApplication([])
    backend = app.platformName()
    if backend not in ("windows", "xcb", "wayland", "wayland-egl"):
        raise RuntimeError(f"Native desktop required, observed {backend}")
    record = {
        "platform": platform.platform(),
        "cpu": platform.processor(),
        "logical_cpu_count": os.cpu_count(),
        "qt_platform": backend,
        "display": [app.primaryScreen().size().width(), app.primaryScreen().size().height()],
        "device_pixel_ratio": app.primaryScreen().devicePixelRatio(),
        "python": sys.version,
        "source_revision": os.getenv("AETHER_CANDIDATE_SHA"),
        "physical_reference_equivalence": "requires reviewer confirmation",
        "human_review": "not performed by this script",
        "cancel_samples_s": [],
        "screenshots": [],
    }
    w = Studio(workspace=root / "workspace")
    w.show()
    try:
        for width, height in ((1024, 768), (1920, 1080)):
            w.resize(width, height)
            app.processEvents()
            path = root / f"native-{width}x{height}.png"
            assert w.grab().save(str(path))
            record["screenshots"].append(path.name)
        p = example("spring").model_dump()
        p["solver"].update(steps=1_000_000, sample_stride=1000)
        for _ in range(10):
            w.replace_project(Project.model_validate(p))
            w.start()
            pump(app, lambda: w.control is not None and w.control.tick >= 1000)
            start = time.perf_counter()
            w.cancel()
            pump(app, lambda: w.thread is None)
            record["cancel_samples_s"].append(time.perf_counter() - start)
            assert w.run.status == "CANCELLED"
            assert (w.history[-1][1] / "manifest.json").is_file()
    finally:
        w.close()
        app.processEvents()
    samples = record["cancel_samples_s"]
    record["cancel_max_s"] = max(samples)
    record["cancel_p95_s"] = float(np.quantile(samples, 0.95))
    record["cancel_target_met_on_this_host"] = max(samples) <= 1.0
    (root / "native-measurements.json").write_text(json.dumps(record, indent=2), encoding="utf-8")
    command = [
        sys.executable,
        str(Path(__file__).with_name("benchmark.py")),
        "--out",
        str(root / "benchmarks"),
    ]
    if args.video:
        command.append("--video")
    subprocess.run(command, check=True)
    print("Native machine measurements collected; human acceptance review remains separate.")


if __name__ == "__main__":
    main()
