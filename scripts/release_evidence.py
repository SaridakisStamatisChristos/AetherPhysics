"""Generate measured release artifacts; raises on failed automated predicates."""

import json
import os
import subprocess
import time
from pathlib import Path

import numpy as np
from PIL import Image

from aetherphysics import simulate, state_digest
from aetherphysics.contracts import SimulationError
from aetherphysics.core import CancelToken
from aetherphysics.exports import export
from aetherphysics.lab_catalogue import example

ROOT = Path("release-evidence")


def probe(path):
    data = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-count_frames",
            "-select_streams",
            "v:0",
            "-show_streams",
            "-show_format",
            "-of",
            "json",
            str(path),
        ],
        capture_output=True,
        text=True,
        check=True,
        timeout=120,
    )
    return json.loads(data.stdout)


def main():
    ROOT.mkdir(exist_ok=True)
    metrics = {
        "commit": os.environ.get("AETHER_CANDIDATE_SHA") or os.environ.get("GITHUB_SHA"),
        "videos": [],
        "plates": [],
    }
    run = simulate(example("spring"))
    before = state_digest(run)
    for width, height, end in [(1920, 1080, 10.0), (1080, 1920, 1.0)]:
        path = ROOT / f"spring-{width}x{height}.mp4"
        start = time.perf_counter()
        meta = export(run, "mp4", path, width=width, height=height, fps=30, end=end)
        data = probe(path)
        stream = data["streams"][0]
        frames = int(end * 30)
        assert int(stream["nb_read_frames"]) == frames
        assert (stream["width"], stream["height"]) == (width, height)
        assert abs(float(data["format"]["duration"]) - end) <= 1 / 30
        assert meta["frame_count"] == frames
        for frame in (0, frames - 1):
            image = ROOT / f"frame-{width}x{height}-{frame}.png"
            subprocess.run(
                [
                    "ffmpeg",
                    "-v",
                    "error",
                    "-y",
                    "-i",
                    str(path),
                    "-vf",
                    f"select=eq(n\\,{frame})",
                    "-frames:v",
                    "1",
                    str(image),
                ],
                check=True,
                timeout=120,
            )
            with Image.open(image) as decoded:
                assert decoded.size == (width, height)
                rgb = np.asarray(decoded.convert("RGB"), dtype=float)
                assert rgb.std() > 5
                record = next(x for x in meta["frame_landmarks"] if x["frame"] == frame)
                t = frame / 30
                assert abs(record["time"] - t) < 1e-12
                # Independent analytic oscillator position and decoded blue body marker.
                body = record["bodies"][0]
                assert abs(body["world"][0] - np.cos(2 * t)) < 0.001
                x, y = (round(a) for a in body["pixel"])
                assert 10 <= x < width - 10 and 10 <= y < height - 10
                patch = rgb[y - 9 : y + 10, x - 9 : x + 10]
                color = (
                    (patch[:, :, 2] - patch[:, :, 0] > 40)
                    & (patch[:, :, 1] - patch[:, :, 0] > 30)
                    & (patch[:, :, 1] > 90)
                )
                yy, xx = np.nonzero(color)
                assert len(xx) > 5, "decoded body marker missing"
                # Compression/chroma subsampling may move the color centroid.
                distance = float(np.hypot(xx.mean() - 9, yy.mean() - 9))
                assert distance <= 4.0, f"decoded body marker mismatch: {distance}"
                record["decoded_marker_distance_px"] = distance
        metrics["videos"].append(
            {"metadata": meta, "ffprobe": data, "wall_s": time.perf_counter() - start}
        )
    for name in ("spring", "projectile", "collision", "binary", "incline", "coupled"):
        scene = simulate(example(name))
        path = ROOT / f"{name}-plate.png"
        meta = export(scene, "png", path, view="plate")
        with Image.open(path) as image:
            assert image.size == (1280, 720)
        metrics["plates"].append({"lab": name, "metadata": meta})
    token = CancelToken()
    token.cancel()
    dest = ROOT / "cancelled.mp4"
    try:
        export(run, "mp4", dest, end=0.1, cancel_token=token)
    except SimulationError as exc:
        assert exc.code == "CANCELLED"
    else:
        raise AssertionError("cancelled export unexpectedly succeeded")
    assert not dest.exists()
    assert state_digest(run) == before
    try:
        export(run, "mp4", ROOT / "missing.mp4", end=0.1, ffmpeg="missing-aetherphysics-encoder")
    except SimulationError as exc:
        assert exc.code == "DEPENDENCY_UNAVAILABLE"
    else:
        raise AssertionError("missing encoder unexpectedly succeeded")
    # Offscreen screenshots are evidence for inspection, not desktop certification.
    from PySide6.QtWidgets import QApplication

    from aetherphysics.gui import Studio

    app = QApplication.instance() or QApplication([])
    window = Studio(workspace=ROOT / "workspace")
    window.resize(1280, 900)
    window.show()
    try:
        for name in (
            "spring",
            "coupled",
            "projectile",
            "free-fall",
            "collision",
            "stack",
            "incline",
            "pendulum",
            "binary",
            "three-body",
        ):
            window.replace_project(example(name))
            window.display_run(simulate(example(name)))
            window.seek(min(len(window.run.time) - 1, len(window.run.time) // 3))
            app.processEvents()
            assert window.grab().save(str(ROOT / f"desktop-{name}.png"))
    finally:
        window.close()
        app.processEvents()
    metrics["desktop"] = f"Qt {app.platformName()}; human desktop review still required"
    (ROOT / "measurements.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    print("Release artifacts generated and machine checks passed")


if __name__ == "__main__":
    main()
