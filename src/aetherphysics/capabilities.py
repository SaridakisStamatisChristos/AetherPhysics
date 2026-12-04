"""Versioned local capability discovery; no optional imports on core startup."""

from dataclasses import dataclass
from importlib.util import find_spec
from shutil import which


@dataclass(frozen=True)
class Capabilities:
    schema_version: int = 1

    def report(self):
        return {
            "version": self.schema_version,
            "project_version": 1,
            "run_version": 1,
            "exchange_version": 1,
            "point_methods": ["euler", "semi_implicit", "verlet", "rk4", "RK45", "DOP853"],
            "rigid2d_installed": find_spec("pymunk") is not None,
            "gui_installed": find_spec("PySide6") is not None
            and find_spec("pyqtgraph") is not None,
            "graphics_installed": find_spec("matplotlib") is not None,
            "video_executables": bool(which("ffmpeg") and which("ffprobe")),
            "local_only": True,
        }
