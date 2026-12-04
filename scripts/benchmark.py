"""Repeatable CPU workloads from handoff §9.2; targets are not guarantees."""

import argparse
import csv
import json
import os
import platform
import statistics
import tempfile
import time
from importlib.metadata import version
from pathlib import Path

import numpy as np

from aetherphysics import Project, export, simulate
from aetherphysics.lab_catalogue import example
from aetherphysics.scene_render import minmax_envelope


def point_workload():
    p = example("spring").model_dump()
    p["bodies"] = []
    p["forces"] = []
    for i in range(100):
        body = f"b{i:03d}"
        p["bodies"].append(
            {
                "id": body,
                "kind": "point",
                "mass": 1.0,
                "position": [1.0, 0.0],
                "velocity": [0.0, 0.0],
            }
        )
        p["forces"].append(
            {
                "id": f"s{i:03d}",
                "type": "spring_anchor",
                "body": body,
                "anchor": [0.0, 0.0],
                "k": 4.0,
                "rest_length": 0.0,
            }
        )
    p["solver"].update(method="rk4", dt=0.001, steps=10000, sample_stride=100)
    return Project.model_validate(p)


def gravity_workload():
    rng = np.random.default_rng(42)
    p = example("binary").model_dump()
    p["bodies"] = [
        {
            "id": f"b{i:03d}",
            "kind": "point",
            "mass": 0.01,
            "position": rng.uniform(-20.0, 20.0, 2).tolist(),
            "velocity": rng.uniform(-0.01, 0.01, 2).tolist(),
        }
        for i in range(128)
    ]
    p["forces"][0].update(softening=0.2, min_separation=0.0)
    p["solver"].update(dt=0.001, steps=1000, sample_stride=10)
    return Project.model_validate(p)


def rigid_workload():
    p = example("collision").model_dump()
    proto = p["bodies"][0]
    rng = np.random.default_rng(42)
    p["bodies"] = [
        {
            **proto,
            "id": f"b{i:03d}",
            "position": [(i % 10) * 1.2, (i // 10) * 1.2 + 1.0],
            "velocity": rng.uniform(-0.2, 0.2, 2).tolist(),
        }
        for i in range(100)
    ]
    p["world"]["gravity"] = [0.0, -9.80665]
    floor = {
        "id": "floor",
        "kind": "static",
        "position": [0.0, 0.0],
        "velocity": [0.0, 0.0],
        "angle": 0.0,
        "angular_velocity": 0.0,
        "geometry": {"type": "segment", "a": [-30.0, 0.0], "b": [30.0, 0.0], "radius": 0.2},
        "material": {"restitution": 0.1, "friction": 0.5},
    }
    p["bodies"].append(floor)
    for body in p["bodies"][:-1]:
        body["material"] = {"restitution": 0.1, "friction": 0.5}
    p["solver"].update(steps=2400, sample_stride=24, iterations=30)
    return Project.model_validate(p)


def check_run(scene):
    run = simulate(scene)
    if run.status != "COMPLETED" or not np.isfinite(run.position).all():
        raise RuntimeError(f"workload invalid: {run.status}: {run.reason}")
    return {
        "samples": len(run.time),
        "bodies": len(run.config.body_ids),
        "energy_delta": float(run.energy[-1] - run.energy[0]),
        "events": len(run.events),
        "max_penetration": float(run.penetration.max()) if run.penetration is not None else None,
    }


def plot_workload():
    x = np.arange(100000, dtype=float) * 0.001
    y = np.sin(x)
    y[23456] = 10.0
    _, v = minmax_envelope(x, y)
    if v.max() != 10.0:
        raise RuntimeError("lost narrow impulse")
    return {"input_samples": len(x), "output_samples": len(v)}


def cpu_model():
    try:
        for line in Path("/proc/cpuinfo").read_text().splitlines():
            if line.startswith("model name"):
                return line.split(":", 1)[1].strip()
    except OSError:
        pass
    return platform.processor() or platform.machine()


def peak_rss():
    try:
        import resource

        value = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        return value if platform.system() == "Darwin" else value * 1024
    except ImportError:
        return None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--video", action="store_true", help="Include three 300-frame CPU exports")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    env = {
        "commit": os.getenv("AETHER_CANDIDATE_SHA") or os.getenv("GITHUB_SHA"),
        "platform": platform.platform(),
        "python": platform.python_version(),
        "cpu": cpu_model(),
        "logical_cpu_count": os.cpu_count(),
        "numpy": version("numpy"),
        "scipy": version("scipy"),
        "pymunk": version("pymunk"),
        "threads": {
            k: os.getenv(k) for k in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS")
        },
        "power_mode": "not observed",
        "reference_hardware": "Observed host; not asserted equivalent to 4 physical cores/16 GB",
    }
    workloads = [
        ("rk4_100x10000", lambda: check_run(point_workload()), 5.0),
        ("gravity_128x1000", lambda: check_run(gravity_workload()), 10.0),
        ("rigid_100x2400", lambda: check_run(rigid_workload()), 5.0),
        ("decimation_100k", plot_workload, 0.25),
    ]
    raw = []
    summaries = []

    def measure(name, fn, target, warmups, repeats):
        for i in range(warmups + repeats):
            start = time.perf_counter()
            result = fn()
            elapsed = time.perf_counter() - start
            raw.append(
                {
                    "workload": name,
                    "phase": "warmup" if i < warmups else "measured",
                    "iteration": i,
                    "wall_s": elapsed,
                    "peak_process_rss_bytes": peak_rss(),
                    "correctness": result,
                }
            )
        samples = [
            row["wall_s"] for row in raw if row["workload"] == name and row["phase"] == "measured"
        ]
        med = statistics.median(samples)
        summary = {
            "workload": name,
            "median_s": med,
            "min_s": min(samples),
            "max_s": max(samples),
            "stdev_s": statistics.stdev(samples),
            "target_s": target,
            "target_statistic": "descriptive_p95" if name == "linked_plot_100k" else "median",
            "target_met_on_this_host": (
                float(np.quantile(samples, 0.95)) if name == "linked_plot_100k" else med
            )
            <= target,
            "descriptive_p95_s": float(np.quantile(samples, 0.95)),
            "repetitions": len(samples),
        }
        if name == "desktop_frame_100":
            summary["p95_budget_s"] = 0.05
            summary["target_met_on_this_host"] = bool(
                summary["target_met_on_this_host"] and summary["descriptive_p95_s"] <= 0.05
            )
        summaries.append(summary)
        print("AETHER_BENCHMARK=" + json.dumps(summary), flush=True)

    for name, fn, target in workloads:
        measure(name, fn, target, 3, 10)
    from PySide6.QtWidgets import QApplication

    from aetherphysics.core import compile_project
    from aetherphysics.gui import Canvas, Studio

    app = QApplication.instance() or QApplication([])
    # Use the actual Studio plot and linked timeline, not a standalone graph proxy.
    scene = example("spring").model_dump()
    scene["solver"].update(steps=99_999, sample_stride=1, saved_sample_limit=100_000)
    long_run = simulate(Project.model_validate(scene))
    assert long_run.status == "COMPLETED" and len(long_run.time) == 100_000
    from aetherphysics import load_run, state_digest
    from aetherphysics.storage import seal

    with tempfile.TemporaryDirectory() as work:
        restored = load_run(seal(long_run, work))
        assert state_digest(restored) == state_digest(long_run)
        long_run = restored
    studio = Studio()
    studio.resize(1280, 900)
    studio.show()
    studio.display_run(long_run)
    app.processEvents()
    plot_index = 0

    def linked_plot():
        nonlocal plot_index
        plot_index = (plot_index + 7123) % len(long_run.time)
        studio.draw_plot()
        studio.slider.setValue(plot_index)
        app.processEvents()
        studio.plot.grab()
        studio.canvas.grab()
        assert studio.canvas.t == long_run.time[plot_index]
        assert studio.cursor.value() == long_run.time[plot_index]
        return {
            "samples": len(long_run.time),
            "linked_index": plot_index,
            "backend": f"Qt {app.platformName()} raster",
        }

    measure("linked_plot_100k", linked_plot, 0.25, 3, 10)
    studio.close()
    scene = rigid_workload()
    cfg = compile_project(scene)
    canvas = Canvas()
    canvas.resize(1920, 1080)
    canvas.show()
    canvas.update_state(
        scene, cfg.initial[0], cfg.initial[1], np.zeros(len(cfg.body_ids)), fit=True
    )
    frame = 0

    def replay_frame():
        nonlocal frame
        frame += 1
        q = cfg.initial[0] + frame * 0.001 * cfg.initial[1]
        canvas.update_state(scene, q, cfg.initial[1], np.zeros(len(cfg.body_ids)), t=frame / 30)
        app.processEvents()
        canvas.grab()
        return {
            "bodies": len(cfg.body_ids),
            "size": [1920, 1080],
            "backend": f"Qt {app.platformName()} raster synthetic playback",
        }

    measure("desktop_frame_100", replay_frame, 1 / 30, 3, 10)
    canvas.close()

    def warm_start():
        studio = Studio()
        studio.show()
        app.processEvents()
        studio.grab()
        studio.close()
        return {
            "backend": f"Qt {app.platformName()} raster",
            "startup": "warm in-process, not cold executable",
        }

    measure("studio_warm_start", warm_start, 5.0, 3, 10)
    if args.video:
        run = simulate(example("spring"))
        with tempfile.TemporaryDirectory() as work:

            def video():
                path = Path(work) / "video.mp4"
                meta = export(
                    run, "mp4", path, width=1920, height=1080, fps=30, end=10.0, overwrite=True
                )
                assert meta["frame_count"] == 300
                return {
                    "frames": meta["frame_count"],
                    "codec": meta["codec"],
                    "bytes": path.stat().st_size,
                }

            measure("mp4_300_frames", video, 120.0, 1, 3)
    (args.out / "measurements.json").write_text(
        json.dumps({"environment": env, "raw": raw, "summaries": summaries}, indent=2),
        encoding="utf-8",
    )
    with (args.out / "raw.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=[
                "workload",
                "phase",
                "iteration",
                "wall_s",
                "peak_process_rss_bytes",
                "correctness",
            ],
        )
        writer.writeheader()
        for row in raw:
            writer.writerow({**row, "correctness": json.dumps(row["correctness"], sort_keys=True)})


if __name__ == "__main__":
    main()
