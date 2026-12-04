"""Matplotlib Agg plates and bounded local FFmpeg encoding."""

from __future__ import annotations

import json
import math
import shutil
import subprocess
import tempfile

import numpy as np

from .contracts import Project, SimulationError
from .scene_render import COLORS, PALETTES, bounds, primitives, replay_state, spring_polyline

VIEWS = (
    "scene",
    "energy",
    "phase",
    "position",
    "velocity",
    "momentum",
    "contact",
    "constraints",
    "plate",
)


def dimensions(width, height):
    if (
        isinstance(width, bool)
        or isinstance(height, bool)
        or not isinstance(width, int)
        or not isinstance(height, int)
        or not 320 <= width <= 4096
        or not 240 <= height <= 4096
        or width * height > 12_000_000
    ):
        raise SimulationError("RESOURCE_LIMIT", "image dimensions must be bounded")
    return width, height


def frame_times(start, end, fps, speed=1.0):
    if (
        not all(math.isfinite(x) for x in (start, end, fps, speed))
        or not 1 <= fps <= 120
        or speed <= 0
        or end <= start
    ):
        raise SimulationError("INVALID_SCHEMA", "invalid clip time or frame rate")
    n = (end - start) / speed * fps
    nearest = round(n)
    count = int(nearest if abs(n - nearest) <= 1e-10 * max(1.0, abs(n)) else math.ceil(n))
    if not 1 <= count <= 36000:
        raise SimulationError("RESOURCE_LIMIT", "video frame count out of bounds")
    return start + np.arange(count) * speed / fps


def figure(width, height, theme, view):
    try:
        from matplotlib.backends.backend_agg import FigureCanvasAgg
        from matplotlib.figure import Figure
    except ImportError as e:
        raise SimulationError("DEPENDENCY_UNAVAILABLE", "install aetherphysics[export]") from e
    palette = PALETTES[theme]
    fig = Figure(
        figsize=(width / 100, height / 100),
        dpi=100,
        facecolor=palette["background"],
        layout="constrained",
    )
    canvas = FigureCanvasAgg(fig)
    if view == "plate":
        gs = (
            fig.add_gridspec(3, 1, height_ratios=[2.6, 1, 1])
            if height > width
            else fig.add_gridspec(2, 2, width_ratios=[1.6, 1])
        )
        axes = (
            [fig.add_subplot(gs[0]), fig.add_subplot(gs[1]), fig.add_subplot(gs[2])]
            if height > width
            else [fig.add_subplot(gs[:, 0]), fig.add_subplot(gs[0, 1]), fig.add_subplot(gs[1, 1])]
        )
    else:
        axes = [fig.add_subplot(111)]
    return fig, canvas, axes


def style_axis(ax, p):
    ax.set_facecolor(p["background"])
    ax.tick_params(colors=p["text"], labelsize=9)
    for s in ax.spines.values():
        s.set_color(p["axis"])
    ax.xaxis.label.set_color(p["text"])
    ax.yaxis.label.set_color(p["text"])
    ax.title.set_color(p["text"])
    ax.grid(color=p["grid"], linewidth=0.65)


def draw_scene(ax, run, project, t, theme, limits=None):
    from matplotlib.patches import Circle, Polygon

    p = PALETTES[theme]
    ax.clear()
    style_axis(ax, p)
    i, q, _v, angles = replay_state(run, t)
    if limits is None:
        limits = bounds(
            project, run.position[0], None if run.angle is None else run.angle[0], run.position
        )
    center, span = limits
    ax.set_xlim(center[0] - span[0] / 2, center[0] + span[0] / 2)
    ax.set_ylim(center[1] - span[1] / 2, center[1] + span[1] / 2)
    ax.set_aspect("equal", adjustable="box")
    ax.axhline(0, color=p["axis"], lw=0.7)
    ax.axvline(0, color=p["axis"], lw=0.7)
    if not project.display.show_grid:
        ax.grid(False)
    if project.display.show_trails:
        for j in range(len(q)):
            trail = run.position[: i + 1, j]
            ax.plot(trail[:, 0], trail[:, 1], color=COLORS[j % len(COLORS)], alpha=0.65, lw=1.3)
    for item in primitives(project, q, angles):
        k = item["kind"]
        if k == "floor":
            ax.axhline(item["y"], color=p["axis"], lw=2)
        elif k in ("spring", "joint", "segment"):
            xy = (
                spring_polyline(item["a"], item["b"])
                if k == "spring"
                else np.stack((item["a"], item["b"]))
            )
            ax.plot(
                xy[:, 0],
                xy[:, 1],
                color=item.get("color", p["spring"]),
                lw=2,
                ls="--" if k == "joint" else "-",
            )
        elif k == "polygon":
            ax.add_patch(
                Polygon(
                    item["vertices"],
                    closed=True,
                    facecolor=item["color"],
                    edgecolor=p["text"],
                    lw=0.8,
                )
            )
        elif k == "circle":
            ax.add_patch(
                Circle(
                    item["center"],
                    item["radius"],
                    facecolor=item["color"],
                    edgecolor=p["text"],
                    lw=0.8,
                )
            )
            tip = item["center"] + item["radius"] * np.array(
                [math.cos(item["angle"]), math.sin(item["angle"])]
            )
            ax.plot([item["center"][0], tip[0]], [item["center"][1], tip[1]], color=p["text"], lw=1)
        elif k == "point":
            ax.plot(*item["center"], marker="o", ms=7, color=item["color"], mec=p["text"])
        if k in ("polygon", "circle", "point"):
            ax.annotate(
                item["id"],
                item["center"],
                xytext=(8, 8),
                textcoords="offset points",
                color=p["text"],
                fontsize=9,
            )
    mass = run.config.mass
    if mass.sum() > 0:
        com = np.sum(q * mass[:, None], axis=0) / mass.sum()
        ax.plot(*com, marker="+", ms=9, mew=1.5, color=p["force"], label="COM")
    unit = "m" if project.units == "SI" else "normalized"
    ax.set_xlabel(f"x ({unit})")
    ax.set_ylabel(f"y ({unit})")
    ax.set_title(
        f"Physical scene  |  t = {t:.3f}" + (" s" if project.units == "SI" else ""),
        fontsize=12,
        loc="left",
    )


def draw_chart(ax, run, project, view, theme, marker=None):
    p = PALETTES[theme]
    ax.clear()
    style_axis(ax, p)
    x = run.time
    y = None
    xlabel = "Time (s)"
    ylabel = view
    if view == "energy":
        y = run.energy
        ylabel = "Mechanical energy (J)"
    elif view == "position":
        y = run.position[:, 0, 0]
        ylabel = "Position x (m)"
    elif view == "velocity":
        y = run.velocity[:, 0, 0]
        ylabel = "Velocity x (m/s)"
    elif view == "phase":
        x = run.position[:, 0, 0]
        y = run.velocity[:, 0, 0]
        xlabel = "Position x (m)"
        ylabel = "Velocity x (m/s)"
    elif view == "momentum":
        y = run.momentum[:, 0]
        ylabel = "Momentum x (kg m/s)"
    elif view == "contact":
        y = run.penetration
        ylabel = "Contact penetration (m)"
    elif (
        view == "constraints" and run.constraint_error is not None and run.constraint_error.shape[1]
    ):
        y = run.constraint_error.max(axis=1)
        ylabel = "Constraint residual (m)"
    if y is None:
        raise SimulationError("UNSUPPORTED_MODEL", f"view unavailable: {view}")
    if project.units == "dimensionless":
        xlabel = xlabel.split(" (")[0] + " (normalized)"
        ylabel = ylabel.split(" (")[0] + " (normalized)"
    ax.plot(x, y, color=COLORS[0], lw=1.7)
    if marker is not None and view != "phase":
        ax.axvline(marker, color=p["force"], lw=1.2, ls="--")
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    ax.set_title(view.capitalize(), loc="left", fontsize=11)


def draw(fig, axes, run, project, t, theme, view, limits):
    p = PALETTES[theme]
    if view in ("scene", "plate"):
        draw_scene(axes[0], run, project, t, theme, limits)
        if view == "plate":
            draw_chart(axes[1], run, project, "position", theme, t)
            draw_chart(axes[2], run, project, "energy", theme, t)
    else:
        draw_chart(axes[0], run, project, view, theme, t)
    fig.suptitle(
        f"{project.title}  ·  {run.status}  ·  simulated",
        color=p["text"],
        fontsize=14,
        fontweight="bold",
    )


def render_image(
    run,
    path,
    fmt,
    view="scene",
    width=1280,
    height=720,
    theme="publication",
    time_s=None,
    transparent=False,
    **unused,
):
    if unused:
        raise SimulationError("INVALID_SCHEMA", f"unknown image options: {list(unused)}")
    dimensions(width, height)
    if view not in VIEWS or theme not in PALETTES:
        raise SimulationError("INVALID_SCHEMA", "unknown view/theme")
    project = Project.model_validate_json(run.config.project_bytes)
    t = float(run.time[-1]) if time_s is None else float(time_s)
    if not math.isfinite(t) or not run.time[0] <= t <= run.time[-1]:
        raise SimulationError("INVALID_SCHEMA", "image time outside run")
    fig, canvas, axes = figure(width, height, theme, view)
    draw(fig, axes, run, project, t, theme, view, None)
    import matplotlib as mpl

    with mpl.rc_context({"svg.hashsalt": "aetherphysics-v1", "svg.fonttype": "none"}):
        fig.savefig(
            path,
            format=fmt,
            dpi=100,
            transparent=transparent,
            metadata={"Date": None} if fmt == "svg" else {"Software": "AetherPhysics"},
        )
    canvas.draw()
    landmarks = []
    if view in ("scene", "plate"):
        _, q, _, _ = replay_state(run, t)
        for body_id, xy in zip(run.config.body_ids, q, strict=True):
            x, y = axes[0].transData.transform(xy)
            landmarks.append(
                {"body_id": body_id, "world": xy.tolist(), "pixel": [float(x), float(height - y)]}
            )
    fig.clear()
    return {
        "landmarks": landmarks,
        "view": view,
        "theme": theme,
        "width": width,
        "height": height,
        "time": t,
        "transparent": transparent,
    }


def encoder_info(ffmpeg=None, ffprobe=None):
    exe = ffmpeg or shutil.which("ffmpeg")
    probe = ffprobe or shutil.which("ffprobe")
    if not exe or not probe:
        raise SimulationError(
            "DEPENDENCY_UNAVAILABLE", "install local FFmpeg and ffprobe or supply executable paths"
        )
    try:
        output = subprocess.run(
            [exe, "-hide_banner", "-encoders"],
            capture_output=True,
            text=True,
            check=True,
            timeout=20,
        ).stdout
        version = subprocess.run(
            [exe, "-version"], capture_output=True, text=True, check=True, timeout=20
        ).stdout.splitlines()[0]
        subprocess.run([probe, "-version"], capture_output=True, check=True, timeout=20)
    except (OSError, subprocess.SubprocessError) as e:
        raise SimulationError("DEPENDENCY_UNAVAILABLE", f"encoder probe failed: {e}") from e
    codec = "libx264" if "libx264 " in output else "mpeg4" if "mpeg4 " in output else None
    if codec is None:
        raise SimulationError("DEPENDENCY_UNAVAILABLE", "no supported CPU MP4 encoder")
    return exe, probe, codec, version


def render_video(
    run,
    path,
    fps=30,
    width=1920,
    height=1080,
    theme="laboratory",
    start=None,
    end=None,
    speed=1.0,
    cancel_token=None,
    on_progress=None,
    ffmpeg=None,
    ffprobe=None,
    **unused,
):
    if unused:
        raise SimulationError("INVALID_SCHEMA", f"unknown video options: {list(unused)}")
    dimensions(width, height)
    if width % 2 or height % 2 or theme not in PALETTES or not isinstance(fps, int):
        raise SimulationError("INVALID_SCHEMA", "MP4 requires even dimensions and integer fps")
    start = float(run.time[0]) if start is None else float(start)
    end = float(run.time[-1]) if end is None else float(end)
    if not run.time[0] <= start < end <= run.time[-1]:
        raise SimulationError("INVALID_SCHEMA", "clip outside run")
    times = frame_times(start, end, fps, speed)
    exe, probe, codec, version = encoder_info(ffmpeg, ffprobe)
    project = Project.model_validate_json(run.config.project_bytes)
    fig, canvas, axes = figure(width, height, theme, "plate")
    limits = bounds(
        project, run.position[0], None if run.angle is None else run.angle[0], run.position
    )
    cmd = [
        exe,
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-s",
        f"{width}x{height}",
        "-r",
        str(fps),
        "-i",
        "-",
        "-an",
        "-c:v",
        codec,
        "-threads",
        "2",
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
        "-f",
        "mp4",
        str(path),
    ]
    frame_landmarks = []
    with tempfile.TemporaryFile() as err:
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=err)
        try:
            for i, t in enumerate(times):
                if cancel_token and cancel_token.cancelled:
                    raise SimulationError("CANCELLED", "video export cancelled")
                draw(fig, axes, run, project, float(t), theme, "plate", limits)
                canvas.draw()
                if i in (0, len(times) - 1):
                    _, q, _, _ = replay_state(run, float(t))
                    frame_landmarks.append(
                        {
                            "frame": i,
                            "time": float(t),
                            "bodies": [
                                {
                                    "id": body_id,
                                    "world": xy.tolist(),
                                    "pixel": [float(px), float(height - py)],
                                }
                                for body_id, xy, (px, py) in zip(
                                    run.config.body_ids,
                                    q,
                                    axes[0].transData.transform(q),
                                    strict=True,
                                )
                            ],
                        }
                    )
                proc.stdin.write(np.asarray(canvas.buffer_rgba())[:, :, :3].tobytes())
                if on_progress:
                    on_progress(i + 1, len(times))
            proc.stdin.close()
            if proc.wait(timeout=120) != 0:
                err.seek(0)
                raise SimulationError(
                    "IO_ERROR", "encoder failed: " + err.read(8192).decode(errors="replace")
                )
        except (BrokenPipeError, OSError, subprocess.SubprocessError) as e:
            raise SimulationError("IO_ERROR", str(e)) from e
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
            if proc.stdin and not proc.stdin.closed:
                proc.stdin.close()
            fig.clear()
    try:
        data = json.loads(
            subprocess.run(
                [
                    probe,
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
            ).stdout
        )
        stream = data["streams"][0]
        duration = float(data["format"]["duration"])
        if (
            int(stream["nb_read_frames"]) != len(times)
            or stream["width"] != width
            or stream["height"] != height
            or abs(duration - len(times) / fps) > 1 / fps + 0.001
        ):
            raise SimulationError(
                "IO_ERROR", "ffprobe output failed dimensional/frame/duration checks"
            )
        # Decode complete stream; includes first and last frame.
        subprocess.run(
            [exe, "-v", "error", "-i", str(path), "-f", "null", "-"],
            capture_output=True,
            check=True,
            timeout=120,
        )
    except (OSError, ValueError, KeyError, IndexError, subprocess.SubprocessError) as e:
        raise SimulationError("IO_ERROR", f"video validation failed: {e}") from e
    return {
        "theme": theme,
        "fps": fps,
        "width": width,
        "height": height,
        "frame_count": len(times),
        "start": start,
        "end_exclusive": end,
        "frame_landmarks": frame_landmarks,
        "first_time": float(times[0]),
        "last_time": float(times[-1]),
        "speed": speed,
        "duration": duration,
        "codec": stream["codec_name"],
        "encoder": version,
    }
